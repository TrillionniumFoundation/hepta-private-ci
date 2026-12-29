"""Local checks for causal encoding, rejection and arithmetic. No network or GPU."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import run
import verify
import transport

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))


class ReplayTests(unittest.TestCase):
    def test_controls(self):
        y=[0,1,1,0,0,0,1,1]
        g=[[int(run.Q*(j+1)//9)]*28 for j in range(8)]
        t=[10+10**8*j for j in range(8)]
        state=run.trace(t,g)
        c=run.train(y,g,state)
        self.assertEqual(c[0],[-x for x in c[2]])
        self.assertEqual(c[3],[0,0])
        self.assertEqual(c[0][0],c[1][0])
        self.assertNotEqual(c[0][1],c[1][1])
        self.assertNotEqual(c[0][1],c[5][1])
        self.assertEqual(c[4][1],0)
        with self.assertRaises(ValueError):
            run.trace(t[::-1],g)
        with self.assertRaises(ValueError):
            run.train(y+[1],g,state)
        with self.assertRaises(ValueError):
            run.trace(t,[r[:-1] for r in g])
        with self.assertRaises(ValueError):
            run.edit(run.np.zeros(1025),[run.Q,0])

    def test_segment_input(self):
        from tools.hcsn.rust_consume_20261228.exercise import panel_input,quant
        repos,times,y=run.read_panels(ROOT)
        prefix=run.encode_cases(y[:,:8],0)
        x=run.np.concatenate((prefix,run.encode_cases(y[:,8:],8)),1)
        expected=run.np.stack([panel_input([s]*8)[0][0] for s in y.tolist()])
        self.assertTrue(run.np.array_equal(quant(x),quant(expected)))
        suffix_changed=y.copy()
        suffix_changed[:,8:]=1-y[:,8:]
        swapped=run.np.stack([panel_input([s]*8)[0][0,:8] for s in suffix_changed.tolist()])
        self.assertTrue(run.np.array_equal(quant(swapped),quant(prefix)))
        self.assertEqual(sha256(quant(x).tobytes()).hexdigest(),
                         json.loads((run.OUT/'JOB.json').read_bytes())['wire']['feature_sha256'])

    def test_round_even(self):
        self.assertEqual([run.mul(v,run.Q//2) for v in [-5,-3,-1,1,3,5]],[-2,-2,0,0,2,2])
        self.assertEqual(run.trace(list(range(8)),[[0]*28]*8),[[0]*28]*8)

    def test_saturation(self):
        result=json.loads((run.OUT/'CHECK.json').read_bytes())
        bins=result['diagnostic_paired_counts']
        self.assertEqual(sum(bins.values()),644)
        self.assertEqual(sum(x for key,x in bins.items() if 'in_range' not in key),500)
        sums=sum(result['diagnostic_paired_minus_empty_summed_brier'].values())
        delta=result['event_mean']['paired']-result['event_mean']['empty']
        self.assertAlmostEqual(sums,644*delta,places=12)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.job=json.loads((run.OUT/'JOB.json').read_bytes())
        self.native=json.loads((run.OUT/'native.json').read_bytes())

    def test_unmodified(self):
        self.assertTrue(verify.verify_native(self.native,self.job)['matched'])

    def test_changes(self):
        for k in ['listed','tree','source','revision','patch','production','authority','deployment','cleanup',
                  'build_command','all_library_tests']:
            sample=deepcopy(self.native)
            sample[k]=None
            with self.subTest(k=k), self.assertRaises(ValueError):
                verify.verify_native(sample,self.job)
        for k in self.native['replay']:
            sample=deepcopy(self.native)
            sample['replay'][k]=None
            with self.subTest(k=k), self.assertRaises(ValueError):
                verify.verify_native(sample,self.job)
        for j in range(2):
            sample=deepcopy(self.native)
            sample['exact_cases'][verify.CASE][j]+=' 1'
            with self.assertRaises(ValueError):
                verify.verify_native(sample,self.job)

    def test_invalid_blocks(self):
        transport.WIRE=self.job['wire']
        transport.Path=Path
        transport.sys=sys
        transport.sha=run.sha
        transport.ensure=run.check
        with TemporaryDirectory() as td:
            path=Path(td)
            saved=sys.argv
            try:
                sys.argv=['replay',str(path)]
                file=path/'block_0'
                file.write_bytes(b'bad')
                with self.assertRaises(ValueError):
                    transport.install_input({},path)
                for i in range(7):
                    (path/('block_'+str(i))).write_bytes(bytes(min(250000,transport.WIRE['length']-250000*i)))
                with self.assertRaises(ValueError):
                    transport.install_input({},path)
                self.assertFalse((path/'packet.bin').exists())
            finally:
                sys.argv=saved


if __name__=='__main__':
    unittest.main()
