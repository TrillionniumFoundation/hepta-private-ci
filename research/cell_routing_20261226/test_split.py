import itertools
import unittest
from fractions import Fraction as F

import numpy as np

from compact import Batch, moments, q24, solve as original
from split_fit import (assemble, fit, improvement, legal, options, path_leaves, rate,
                       routed, selection, solve)


def data(n=512):
    x = np.zeros((n,65),dtype=np.uint8)
    x[:,64] = 1
    x[:,0] = np.arange(n)%2
    x[:,1] = np.arange(n)//2%2
    y = np.bitwise_xor(x[:,0],x[:,1]).astype(int)
    return Batch(x,y,np.arange(n)//4%3,np.arange(n)//12,np.zeros(n,int),
                 np.arange(n)%4,2)


class Split(unittest.TestCase):
    def test_full_search(self):
        nodes = {i:{"bit":0 if i<16 else -1} for i in range(1,32)}
        rows = list(options(nodes))
        self.assertEqual(len(set(rows)),677)
        self.assertEqual(len(rows),677)
        for path in rows:
            leaves = set(path_leaves(path))
            self.assertEqual(len(leaves),len(path)+1)
            self.assertFalse(leaves & set(path))
            self.assertTrue(all(i==1 or i//2 in path for i in path))
            self.assertEqual(sum(F(1,2**(i.bit_length()-1)) for i in leaves),1)

    def test_known_xor(self):
        t = data()
        nodes, params, diag = fit(t,False)
        reverse, p2, other = fit(t,True)
        self.assertEqual((nodes,diag),(reverse,other))
        self.assertEqual(nodes[1]["bit"],0)
        self.assertEqual(diag["compared"],4)
        self.assertGreater(diag["root_loss"],diag["full_loss"])
        for i in nodes:
            np.testing.assert_array_equal(params[i],p2[i])
        z,labels,_ = routed(t,nodes,params)
        pred,effort = assemble(len(t.y),(1,),z,labels)
        np.testing.assert_array_equal(t.y,pred)
        self.assertEqual(effort,len(t.y))

    def test_exact_flat_root(self):
        d = data()
        sums = moments(d.x,d.y,2)
        parent = solve(sums,len(d.y))
        np.testing.assert_array_equal(q24(parent.w),q24(original(sums)))
        half = solve(sums//2,len(d.y))
        gain,error = improvement(parent,(half,half))
        self.assertAlmostEqual(gain,0)
        self.assertLess(error,1e-9)
        with self.assertRaises(ValueError):
            improvement(parent,(parent,half))

    def test_minimum_support(self):
        t = data()
        self.assertFalse(legal(t,np.arange(63)))
        self.assertTrue(legal(t,np.arange(64)))
        t.teacher.fill(0)
        self.assertFalse(legal(t,np.arange(64)))
        self.assertEqual(fit(t,False)[0][1]["bit"],-1)

    def test_exact_task_balance(self):
        good = np.array([True,False,False,False,True])
        groups = [[np.array([0]), np.array([1,2,3])],[np.array([4])]]
        self.assertEqual(rate(good,groups),(F(1,2),F(1)))

    def test_prune_against_transfer(self):
        scores = {():(F(1,2),F(1,2)),(1,):(F(1,3),F(1)),
                  (1,3):(F(2,3),F(1,2)),(1,2):(F(2,3),F(1,2)),(1,2,3):(F(1,2),F(1,2))}
        for reverse in (False,True):
            winners,count = selection(scores,reverse)
            self.assertEqual(count,4)
            self.assertEqual(winners,dict(main=(1,2),mean=(1,),root=(),full=(1,2,3)))

    def test_gain_enumeration(self):
        x = np.zeros((4,65),np.uint8)
        x[:,0] = [0,0,1,1]
        x[:,1] = [0,1,0,1]
        x[:,-1] = 1
        for values in itertools.product(range(3),repeat=4):
            labels = np.array(values)
            for mask in (np.arange(4)<2,np.array([True,False,True,False])):
                root = solve(moments(x,labels,3),4)
                pair = tuple(solve(moments(x[k],labels[k],3),4) for k in (mask,~mask))
                delta, gap = improvement(root,pair)
                self.assertGreaterEqual(delta,-1e-10)
                self.assertLess(gap,1e-10)


if __name__ == "__main__":
    unittest.main()
