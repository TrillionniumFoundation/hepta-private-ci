from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from ..direct_few.study import partition
from ..direct_few.test_few import fixture
from ..direct_process.test_process import sample
from ..direct_telecom.freeze import PRIMARY
from .guard import ALLOWANCE,LEVELS,audit,choose,decode,encode,fit,moments
from .study import evaluate,filtered,learn,local


class Guard(TestCase):
    def test_cover(self):
        for i in [0,1,4,127,65532,65534]:
            for x in [F(i,LEVELS),F(2*i+1,2*LEVELS),F(i+1,LEVELS)]:
                p,a,b = decode(encode([x]*4))
                self.assertTrue(0<=a[0]<=x<=b[0]<=1)
                self.assertEqual(p[0],F(round(LEVELS*x),LEVELS))
        with self.assertRaises(ValueError):
            decode(bytes(7))
        with self.assertRaises(ValueError):
            encode([F(-1)]*4)

    def test_exact(self):
        p = np.array([0.,.5,1.])
        y = np.array([1.,1.,0.])
        self.assertEqual(moments(p,y,np.array([0,0,1])),[F(1,2),F(5,8),F(9,16),F(1,8)])
        self.assertEqual(moments(p,y,np.array([0,0,0])),[F(2,3),F(1,2),F(5,12),F(1,6)])

    def test_fallback(self):
        x = [F(1,2),F(1,2),F(1,4)-F(1,65535),F(1,4)]
        c,a,b = decode(encode(x))
        coeff,ok,bound,_,_ = choose(c,a,b)
        self.assertFalse(ok)
        self.assertEqual(coeff[1],0.)
        self.assertLessEqual(bound,ALLOWANCE)
        self.assertLess(ALLOWANCE,F(59,10**12))

    def test_strict(self):
        x = [F(1,2)]*4
        c,a,b = decode(encode(x))
        coeff,ok,bound,_,_ = choose(c,a,b)
        self.assertTrue(ok)
        self.assertLess(bound,0)
        self.assertEqual(coeff[1],1.)

    def test_actual(self):
        blocks = sample()[0]
        models = {"one":{PRIMARY:np.zeros(321)}}
        shared,paths,ledger,reports,_ = learn(blocks,models)
        self.assertEqual(sum(ledger["guard"].values()),539)
        self.assertFalse(reports["one"]["accepted"])
        x,y,ids = (np.concatenate(v) for v in zip(*blocks,strict=True))
        query = (np.c_[np.ones(len(x)),x],y,np.arange(len(y))%50)
        assessment = evaluate(shared,paths,query,np.ones(len(y),bool))
        self.assertEqual(assessment["scores"]["task"]["brier"],assessment["scores"]["task"]["clean_brier"])
        for i in range(8):
            params,cost,proof = fit(blocks,np.random.default_rng(i).normal(size=321))
            verdict = audit(params,proof)
            self.assertLessEqual(verdict["installed"],verdict["bound"])

    def test_local(self):
        table = fixture()
        blocks,query,_ = partition(table,False,8)
        self.assertEqual(local(blocks).tolist(),[1,0,0,1,0,0,1,0])
        k = "032"
        table[k] = [(t,items,"0") for t,items,h in table[k]]
        keep,details = filtered(table,8,False,query)
        self.assertEqual(details["ignored_episodes"],4)
        self.assertEqual(keep.sum(),490)
