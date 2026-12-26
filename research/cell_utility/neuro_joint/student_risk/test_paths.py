from fractions import Fraction as F
from itertools import product
import json
from math import comb
import unittest

import numpy as np

from . import paths as p,train


class Planner(unittest.TestCase):
    def test_rational(self):
        e=np.array([[[8,1],[2,1],[7,3],[1,4]]],np.int64)
        values=p.beta4(e)[0].tolist()
        self.assertEqual(values,[4,11,10,25,4])
        for d in range(16):
            t=F(d,15)
            full=sum(F(v,4)*comb(4,j)*t**j*(1-t)**(4-j) for j,v in enumerate(values))
            direct=sum(comb(3,j)*t**j*(1-t)**(3-j)*(a*t+b*(1-t))
                       for j,(a,b) in enumerate(e[0].tolist()))
            self.assertEqual(full,direct)

    def test_brute_force(self):
        rng=np.random.default_rng(24122699)
        paths=np.array(list(product(range(6),repeat=4)))
        for _ in range(8):
            reward=rng.integers(-50,51,size=(6,2))
            risk=rng.integers(0,30,size=(6,2))
            risk[0]=0
            candidates=p.Choices(np.arange(6),None,reward,risk)
            weights=rng.integers(0,20,size=(17,4,2))
            for name in p.MODES:
                ids,actual=p.optimal(weights,candidates,name,cap=8)
                if name=="open":
                    legal=paths
                elif name=="endpoint":
                    legal=paths[risk[paths].max(axis=(1,2))<=8]
                else:
                    legal=paths[p.beta4(risk[paths]).max(axis=1)<=32]
                expected=(weights.reshape(17,-1)@reward[legal].reshape(len(legal),-1).T).max(axis=1)
                self.assertTrue(np.array_equal(actual,expected))
                self.assertTrue(np.array_equal(actual,(weights*reward[ids]).sum(axis=(1,2))))

    def test_no_path(self):
        utility=np.array([[2,3]],np.int64)
        risk=np.array([[7,7]],np.int64)
        candidates=p.Choices(np.arange(1),None,utility,risk)
        with self.assertRaises(ArithmeticError):
            p.optimal(np.ones((1,4,2),np.int64),candidates,"bernstein",cap=1)

    def test_counts(self):
        lock=json.loads((train.HERE/"lock.json").read_bytes())
        self.assertEqual(lock["train_configs"],len(train.configurations()))
        self.assertEqual(len(lock["states"]),4)
        for info in lock["states"].values():
            self.assertLessEqual(info["bernstein"]["beta4_max"],4*p.CAP)
            self.assertLessEqual(info["endpoint"]["endpoint_max"],p.CAP)
            self.assertLessEqual(info["choices"],3**8)
