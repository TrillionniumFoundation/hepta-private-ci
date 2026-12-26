import unittest

import numpy as np
from .interval import L, K, margins, optimum


class Edit(unittest.TestCase):
    def test_edges(self):
        for a,b,want in [([],[],[0,0]),([-2,2],[-1,3],[-2,1]),
                         ([1,2,2],[2,2,3],[1,1]),([-L,L],[-L+1,L+1],[-L,1])]:
            self.assertEqual(optimum(np.array(a,dtype=int),np.array(b,dtype=int)),want)

    def test_against_direct(self):
        rng = np.random.default_rng(114)
        for repeat in range(200):
            y = rng.integers(0,K,20)
            q = rng.integers(-3,4,(len(y),K))
            offsets = np.r_[0,1,2,4,7,10,15,20]
            q[np.arange(10),y[:10]] += 3
            a,b,fail,l,r,_,_ = margins(q,y,offsets)
            self.assertFalse(np.any(fail & (a<b)))
            data = []
            for i in range(-7,8):
                v = q.copy()
                v[:,0] += i
                hit = v.argmax(axis=1) == y
                full = np.logical_and.reduceat(hit,offsets[:-1])
                self.assertTrue(np.array_equal(full,(a<=i)&(i<b)))
                data.append((i,full.sum(),hit.sum()))
            for k,bounds in [(1,(a,b)),(2,(l,r))]:
                best = min(data,key=lambda d:(-d[k],abs(d[0]),d[0]))
                self.assertEqual(optimum(*bounds),[best[0],best[k]])
