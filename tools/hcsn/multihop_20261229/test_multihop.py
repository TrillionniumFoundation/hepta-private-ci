"""Check native words, execution and archived holdout metrics."""
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np

from .native import Writer
from .facts import D,START,USED,check,codes,decode,direct,encode,facts,number
from .physical import CLOCK,NORMAL,Resident,L
from ..standalone_20261228.hcsn import renewal

DATA=Path(__file__).resolve().parents[3]/'research/hcsn_multihop_20261229'


def receipt(name):
    return json.loads((DATA/(name+'.json')).read_bytes())


class MultiHop(unittest.TestCase):
    def test_domain(self):
        for val in ['Q0','P1','Q010','Q-12','Q4294967296','Q','Q一']:
            with self.assertRaises(ValueError):number(val,'Q')
        self.assertEqual(number('Q4294967295','Q'),2**32-1)
        for path in [[(2,())],[(2,(1,)*5)],[(0,(3,))],[(7,(65536,))]]:
            with self.assertRaises(ValueError):encode(path)
        with self.assertRaises(ValueError):facts([], 'new_triples')
        self.assertEqual(facts([{'orig':{'triples':[['Q1','P1','Q3'],['Q1','P1','Q4']]}}],
                               'triples'),{(1,1):0})

    def test_decode_threshold(self):
        q=[(1,(1,1))]
        h=encode(q)
        h[0,0,START+32:START+96]=codes([3,5],32).ravel()
        self.assertEqual(decode(h,q),[(3,5)])
        for bad in [0,.96,-1.031,np.nan,np.inf]:
            h[0,0,START+32]=bad
            self.assertEqual(decode(h,q),[()])

    def test_direct_missing(self):
        self.assertEqual(direct({(1,2):3},[(1,(2,2)),(9,(2,))]),[(3,),()])

    def test_clock(self):
        v=np.array([[-48,-24,24]],dtype='<f4')[:,None]
        response,_=renewal(v,np.full_like(v,CLOCK))
        changed,_=renewal(v,np.zeros_like(v))
        self.assertLess(float(abs(response[0,0,0])),1e-6)
        self.assertGreater(float(abs(changed[0,0,0])),1.e-3)
        self.assertAlmostEqual(float(response[0,0,-1])*.5*float(NORMAL)/np.sqrt(L),1.,places=5)

    def test_native(self):
        with tempfile.TemporaryDirectory() as d:
            writer=Writer(d)
            ids=[0]+[1<<j for j in range(32)]+[2**32-1,21,34]
            bits=writer.emit(ids)
            self.assertTrue(np.all(bits[0]==0))
            self.assertEqual(bits[1:].tobytes(),(codes(ids[1:],32)*NORMAL).tobytes())
            for bad in [-1,2**32,1.5,True]:
                with self.assertRaises(ValueError):writer.emit([bad])

    def test_structured(self):
        for key,m,changed in (('CF-3k-v2',2066,149928),('T',1861,4464)):
            r=receipt(key)
            self.assertEqual(r['old']['end'],r['pins'][2])
            self.assertEqual(r['edited']['end'],m)
            self.assertEqual(r['update']['changed'],changed)
            self.assertEqual(r['edited'],r['table'])
            self.assertTrue(r['rollback_exact'] and r['reapply_exact'])
            for bad in ('gate','cut','wrong_clock','frozen'):
                self.assertEqual(r[bad]['end'],0)
            for t in r['trace']:
                self.assertFalse(t.get('table_disagrees',0))
            self.assertEqual(r['probes']['missing_rejected'],512)

    def test_language(self):
        for key,m,n in (('CF-3k-v2',2541,8400),('T',3349,5604)):
            r=receipt('E_'+key)
            self.assertEqual(r['table_disagrees'],0)
            self.assertTrue(r['compile']['bit_reversal'])
            self.assertEqual(r['heldout']['single']['correct'],m)
            self.assertEqual(r['heldout']['single']['n'],n)
