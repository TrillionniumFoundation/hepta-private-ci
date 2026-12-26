from itertools import combinations
import random
import unittest
import numpy as np

from ..locality.project import project
from ..witness.lower import SCALE
from .bounds import upper
from .choose import solve


def brute(m,k,undirected):
    n = len(m)
    options = [(i,j) for i in range(n) for j in range(n) if (i<j if undirected else i!=j)]
    for count in range(len(options)+1):
        for cut in combinations(options,count):
            if all(sum(m[i][j] for j in range(n) if (i,j) not in cut and
                 (not undirected or (j,i) not in cut))<=k for i in range(n)):
                return count


class TopologyTests(unittest.TestCase):
    def test_small(self):
        g = random.Random(9251)
        for u in (True,False):
            for _ in range(45):
                n = 4 if u else 3
                m = [[g.randrange(5) for _ in range(n)] for _ in range(n)]
                for k in range(4,10):
                    self.assertEqual(solve(m,k,u)["count"],brute(m,k,u))
        with self.assertRaises(ValueError):
            solve([[2]],1,False)

    def test_fixed_solution_cost(self):
        rng = np.random.default_rng(71)
        for j in range(1,36):
            x = rng.normal(size=j+1).astype(np.float32)
            t = j-1
            y = project(x,t)[0].astype(np.float32)
            rival = np.delete(y,t).max()
            if float(y[t])-float(rival)<1.:
                y[t] = np.nextafter(y[t],np.float32(np.inf))
            a = np.exp(x.astype(float))
            b = np.exp(y.astype(float))
            p,q = a/a.sum(),b/b.sum()
            value = float(p@np.log(p/q))
            self.assertTrue(value-1e-12<=upper(x,y,t)/SCALE<=value+.01)
        with self.assertRaises(ValueError):
            upper(x,x,0) if x[0]<x[1] else upper(x,x,1)
