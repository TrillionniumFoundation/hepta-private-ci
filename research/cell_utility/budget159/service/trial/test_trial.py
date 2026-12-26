from collections import Counter
from fractions import Fraction as F
import unittest
from .gate import (EPOCH,HEADER,MEMBERS,N,Window,Pool,direction,normalize,
                   thresholds,CRITERIA)
from .train import bp,decide
from .score import summarize
from ..support import FULL,counts,integrate,LEVELS,TOTAL


class Trial(unittest.TestCase):
    def test_sign(self):
        for x in (0,1):
            for action in (0,1):
                for target in (0,1):
                    self.assertEqual(normalize(x,action,action==target),x==target)
        for invalid in (0,2,"yes"):
            with self.assertRaises(ValueError):
                normalize(0,1,invalid)

    def test_lifecycle(self):
        p=Pool(MEMBERS)
        with self.assertRaises(ValueError):
            p.produce()
        for frame in (b"",HEADER.pack(EPOCH+1,0,N),HEADER.pack(EPOCH,0,N+1)):
            with self.assertRaises(ValueError):
                p.receive(frame)
        for j in MEMBERS:
            q=Window(j)
            with self.assertRaises(ValueError):
                q.report()
            with self.assertRaises(ValueError):
                q.append(0,0,1,False,False)
            for i in range(N):
                q.append(i,1,0,False,True)
            p.receive(q.report())
            with self.assertRaises(ValueError):
                p.receive(q.report())
        first=p.produce()
        self.assertEqual(p.use(first),4)
        p.revoke(6)
        self.assertEqual(p.use(p.produce()),4)
        with self.assertRaises(ValueError):
            p.use(first)
        with self.assertRaises(ValueError):
            p.receive(HEADER.pack(EPOCH,6,N))

    def test_boundaries(self):
        for n in (N,7*N,8*N):
            for criterion in CRITERIA:
                for i,v in enumerate(thresholds()[str(n)][criterion]):
                    for k,b in [(v-1,i),(v,i+1)]:
                        self.assertEqual(direction(n,k,criterion),b)
                        self.assertEqual(direction(n,n-k,criterion),-b)

    def test_aggregation(self):
        frames=[HEADER.pack(EPOCH,j,3640) for j in MEMBERS]
        row,_=decide(frames)
        self.assertEqual(row["arms"]["primary"],4)
        self.assertEqual(row["logical_bytes"],56)
        self.assertEqual(round(8*N*bp(8*N,row["k"],128)),row["k"])
        with self.assertRaises(ValueError):
            decide(frames[:-1]+[frames[0]])

    def test_prices(self):
        groups=Counter({(c,f,-1):v for c,f,v in counts()})
        for i,level in enumerate(LEVELS,1):
            for sign in (1,-1):
                a=summarize(groups,TOTAL,i*sign,FULL,False)
                b=integrate(level,FULL if sign==1 else 1-FULL)
                self.assertEqual(a,{k:b[k] for k in a})
        self.assertEqual(summarize(groups,TOTAL,0,FULL,False)["gain"],0)
        self.assertLess(summarize(groups,TOTAL,4,FULL,True)["gain"],0)
