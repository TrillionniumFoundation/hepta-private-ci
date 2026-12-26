import unittest
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
from math import comb
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_reserve_choice.execute import schedule
from .slots import rotate,walk,clocks
from .exact import distribution,convolve,scored,describe


class Check(unittest.TestCase):
    def test_rotation(self):
        for n,k in ((5,5),(9,2),(11,4)):
            v = [rotate(range(n),2,1,k,i) for i in range(n)]
            self.assertTrue(all(x.count(1)==k for x in v))
            self.assertTrue(all(x.count(1)==k for x in zip(*v)))

    def test_exhaustion(self):
        rows = [[(0,1,1),(1,0,1),(0,1,0),(0,0,1)],[(1,1,1),(1,1,0),(0,0,0),(1,0,1)]]
        d = distribution(rows,2,1)
        full = defaultdict(Counter)
        for path in product(range(3),repeat=8):
            i,j = path.count(0),path.count(1)
            if i+j>5:
                continue
            hits = switches = 0
            for row,p in zip(rows,(path[:4],path[4:]),strict=True):
                hits += sum(v[r]-v[2] for v,r in zip(row,p,strict=True))
                switches += sum(a!=b for a,b in zip((1,*p),p))-1
            full[i,j][hits,10*hits-switches] += 1
        self.assertEqual(d,full)
        joined = convolve(d[0,5],d[1,4])
        info = describe(joined,0,0,True)
        self.assertEqual(info["total"],comb(8,5)*8*comb(7,4))
        self.assertEqual(sum(info["net10"][k] for k in ("better","equal","worse")),info["total"])

    def test_sweep(self):
        tasks = mock([(0,0),(1,3),(2,3),(9,9)],(0,1,0,0))
        tasks["b"] = mock([(1,2),(2,2),(4,4),(10,11)],(1,0,1,1))["a"]
        dates = calendar(tasks,ZERO)
        prior = [F(1,3),F(1,2),F(1,4)]
        for keyed in (False,True):
            for d in (None,0,1,2,3,7,100):
                info,_,choices,events = schedule(tasks,dates,prior,keyed,d,2,60,False)
                _,path,bits = walk(tasks,clocks(dates),prior,keyed,2,None if d is None else 1000000*d)
                self.assertEqual(path,tuple(x[2] for x in choices))
                self.assertEqual(tuple(x[2] for x in bits),tuple(x[3] for x in events if x[0]))
                self.assertLessEqual(sum(i!=2 for i in path),5)


if __name__=="__main__":
    unittest.main()
