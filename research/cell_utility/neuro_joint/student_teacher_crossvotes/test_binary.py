import unittest
from itertools import product
import numpy as np
from .binary import IntegerGate
from .margin import solve


class Binary(unittest.TestCase):
    def test_small(self):
        rng=np.random.default_rng(8721)
        count=0
        for dim in range(1,8):
            for _ in range(5):
                a=np.zeros((2,87,dim),dtype=np.int64)
                a[:,:4,:]=rng.integers(-3,5,size=(2,4,dim))
                values=[]
                for word in product((0,1),repeat=dim):
                    v=a@np.array(word)
                    if v.min()>=0:
                        values.append(int(v.sum(axis=1).min()))
                fee=solve(a,True)
                result=IntegerGate(a,fee,[500]).answer()
                self.assertEqual(result[:2],[max(values)]*2)
                count+=result[3]
        self.assertGreater(count,0)

    def test_unexplored(self):
        a=np.zeros((2,87,2),dtype=np.int64)
        a[:,:2,:]=[[-2,1],[7,-1]]
        receipt=solve(a,True)
        self.assertEqual(receipt[:2],["5/2","5/2"])
        self.assertEqual(IntegerGate(a,receipt,[0]).answer()[:2],[0,2])
        self.assertEqual(IntegerGate(a,receipt,[50]).answer()[:2],[0,0])
