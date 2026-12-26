from itertools import product
from unittest import TestCase
from .opt import Message,path,solve,subsets

EDGES = {k:(0,1) for k in range(128)}
HALF = (0,0,2,60,15,100)


def chain(count,required=False):
    result = [Message(1,(),(HALF,),{},{},{},{},frozenset())]
    old = {}
    for i in range(count):
        v = 90-10*i
        fresh = {k:v for k in (0,2,3,5,6,8,9)}
        own = {k:v for k in (2,3,5)}
        own[0] = v+1
        result.append(Message(2+i,(),(),own,{0:v},old,fresh,
                              frozenset({0} if required else {})))
        old = fresh
    return result


class Trial(TestCase):
    def test_nonmonotone(self):
        repeated = chain(3)
        a = solve(repeated,EDGES)
        self.assertEqual(a[:6],[1,1,0,1,2,0])
        self.assertEqual(sum(a[6:10]),93)
        self.assertEqual(sum(a[10:14]),96)
        self.assertEqual(a[14:],[93,1,93])
        self.assertEqual(solve(chain(2),EDGES)[15],0)
        self.assertEqual(solve(chain(1,True),EDGES)[:4],[1,1,1,0])

    def test_small(self):
        links = [chain(j) for j in range(5)]
        choices = list(subsets({0}))
        for n in (2,3,4,5):
            brute = min(sum(sum(path(rows,EDGES,set(mask))) for rows,mask in
                            zip(links[:n],selection,strict=True))
                        for selection in product(choices,repeat=n))
            self.assertEqual(brute,sum(solve(rows,EDGES)[14] for rows in links[:n]))

    def test_limits(self):
        pairs = tuple((k,*HALF[1:]) for k in range(13))
        answers = {k:50 for k in range(13)}
        rows = [Message(1,(),pairs,{},{},{},{},frozenset()),
                Message(2,(),(),{},answers,{},answers,frozenset())]
        r = solve(rows,EDGES)
        self.assertEqual(r[3:6],[13,0,1])
        self.assertTrue(r[16]<=r[14])
        with self.assertRaises(ValueError):
            solve(rows[1:],EDGES)
        with self.assertRaises(ValueError):
            solve(rows[:1]+rows,EDGES)
