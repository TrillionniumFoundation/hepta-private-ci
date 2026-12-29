"""Offline controls for budget geometry, exact fp32 accounting and cold artifact loading."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from inputs import HERE,ARTIFACTS,cases,supplied
from solver import D2,D4,HEADER_BYTES,SLOT,CAP_BYTES,balls,exact_fixed,exact_local,line_limit
from reader import Reader,export,layout,sha,valid


class TestBudget(unittest.TestCase):
    def test_joint_infeasibility(self):
        # A single normalized row requires sqrt(.96); the previous update is orthogonal of size .6.
        ok,reason,a,b=balls(.96,.96,.6,1.)
        self.assertFalse(ok)
        self.assertEqual(reason,'separation')
        self.assertAlmostEqual(a+b,.4)
        self.assertTrue(balls(1.,1.,0.,1.)[0])
        self.assertEqual(balls(1.1,.2,0.,1.)[1],'cumulative')
        self.assertEqual(balls(.1,1.1,0.,1.)[1],'step')

    def test_real_separation(self):
        d=json.loads((HERE/'results/0.1B.json').read_bytes())['decisions']['fixed4']['fixed'][39]
        self.assertEqual(d['status'],'separation')
        self.assertLess(d['required_step'],1.)
        self.assertLess(d['required_norm'],4.)
        self.assertLess(d['gap'],-.17)

    def test_segment_limit(self):
        v=np.array([2.,0.])
        self.assertAlmostEqual(line_limit(v,np.array([-.5,0.]),1.),.75)
        self.assertAlmostEqual(line_limit(v,np.array([.5,0.]),1.),.25)
        self.assertEqual(line_limit(v,np.array([1.,0.]),1.),0.)
        self.assertEqual(line_limit(v*.1,np.zeros(2),1.),1.)

    def test_exact_stored_norm_arithmetic(self):
        a=np.array([0.,-0.,2.**-149,-2.**-126,1.,-.123456789],'<f4')
        b=a[::-1]
        f=lambda x:Fraction.from_float(float(x))
        exact=sum((f(x)-f(y))**2 for x,y in zip(a,b))
        self.assertEqual(Fraction(exact_fixed(a,b),D2),exact)
        self.assertEqual(Fraction(exact_local(a,b),D4),
              (1+sum(f(x)**2 for x in a))*sum(f(x)**2 for x in b))
        slight=np.array([1.,2.**-149],'f')
        self.assertEqual(float(np.linalg.norm(slight)),1.)
        self.assertGreater(exact_fixed(slight,np.zeros_like(slight)),D2)

    def test_semantic_input(self):
        x=cases()[0].copy()
        valid(x)
        for col,wrong in ((0,np.nan),(12,-.2),(16,.3),(22,1.01)):
            item=x.copy()
            item[0,col]=wrong
            with self.assertRaises(ValueError):
                valid(item)
        with self.assertRaises(ValueError):
            valid(x[:3])

    def test_header_and_overload(self):
        w=supplied('0.1B').head[20:28].copy()
        empty=np.zeros(0,SLOT)
        w[0,0]+=1.1
        wire=layout('0.1B','fixed',1,1025,0,[0],w,empty)
        with TemporaryDirectory(dir=HERE) as tmp:
            p=Path(tmp)/'field.bin'
            p.write_bytes(wire)
            with self.assertRaisesRegex(ValueError,'cumulative norm'):
                Reader(p,sha(wire))
            for data in (wire[:-1],wire+b'x',wire[:100]+b'!'+wire[101:]):
                p.write_bytes(data)
                with self.assertRaises(ValueError):
                    Reader(p,sha(data))

    def test_external_digest_and_exclusive_export(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            p=Path(tmp)/'field.bin'
            info=export('0.1B','local1_160',p)
            self.assertEqual(info['bytes'],CAP_BYTES)
            with self.assertRaises(FileExistsError):
                export('0.1B','fixed1',p)
            with self.assertRaisesRegex(ValueError,'external digest'):
                Reader(p,'0'*64)
            with Reader(p,info['sha256']) as r:
                self.assertEqual((r.count,r.capacity),(160,160))
                self.assertLess(r.norm,.317)
                self.assertFalse(r.records.flags.writeable)

    def test_capacity_same_file_budget(self):
        for size in ARTIFACTS:
            d=json.loads((HERE/'results'/(size+'.json')).read_bytes())['paths']
            for radius in [1,4]:
                equal=d['hybrid'+str(radius)+'_equal']
                self.assertLessEqual(equal['file_bytes'],CAP_BYTES)
                self.assertGreater(equal['file_bytes']+SLOT.itemsize,CAP_BYTES)
                local=d['local'+str(radius)+'_128']
                self.assertEqual(local['accepted'],128)
                self.assertEqual(local['slot_status']['full'],32)
                self.assertEqual(local['file_bytes'],HEADER_BYTES+128*SLOT.itemsize)

    def test_real_cli_round_trip(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            cmd=[sys.executable,'-B',str(HERE/'reader.py')]
            path=Path(tmp)/'test.bin'
            meta=json.loads(subprocess.check_output(cmd+['export','0.1B','local1_160',str(path)]))
            sample=subprocess.check_output(cmd+['example','159'])
            result=json.loads(subprocess.check_output(cmd+['read',str(path),'--sha256',meta['sha256']],
                                                       input=sample))
            expected=json.loads((HERE/'results/reopen.json').read_bytes())['0.1B']['local1_160']['one']
            self.assertEqual(result['actions'],0)
            np.testing.assert_allclose(result['ACT']+result['LEARN'],expected,atol=2e-5,rtol=0)


if __name__=='__main__':
    unittest.main()
