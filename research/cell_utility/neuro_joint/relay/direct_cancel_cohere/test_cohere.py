from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_cancel_read.task import Case,truth
from ..direct_cancel_cells.model import LABELS
from .project import feasible,projection,vertex,sub,dot,member
from .frame import upload,download,Reader
from .replay import route,candidates


A = ("A","2024-05-13")
B = ("B","2024-05-14")
C = ("C","2024-05-15")


class Test(TestCase):
    def test_vertices(self):
        for keys in (({A},{A}),({A},{A,B}),({A,B},{A}),({A,B},{A,C}),({A},{B})):
            for a,b in product((False,True),repeat=2):
                names = sorted(keys[0]|keys[1])
                actual = set()
                for vals in product(("flying","cancelled","available"),repeat=len(names)):
                    m = dict(zip(names,vals))
                    actual.add(tuple(LABELS.index(truth(base,tuple(m[k] for k in group)))
                                     for base,group in zip((a,b),keys)))
                self.assertEqual(actual,set(feasible(*keys,a,b)))

    def test_project(self):
        p = (F(1,4),F(1,4),F(1,2))
        r = (F(2,3),F(0),F(1,3))
        same = feasible({A},{A},False,False)
        q,credit = projection(same,p+r)
        self.assertEqual(q,tuple((x+y)/2 for x,y in zip(p,r))*2)
        self.assertEqual(credit,dot(sub(p,r),sub(p,r))/2)
        for s in (same,feasible({A,B},{A},True,False),feasible({A},{A,B},False,True)):
            for old in (p+r,r+p,vertex(1,0)):
                v,d = projection(s,old)
                self.assertTrue(member(s,v))
                costs = []
                for i,j in s:
                    y = vertex(i,j)
                    costs.append(dot(sub(y,old),sub(y,old))-dot(sub(y,v),sub(y,v)))
                self.assertEqual(min(costs),d)
                self.assertEqual(projection(s,v),(v,F(0)))

    def test_wire(self):
        f = (F(1,2),F(1,2),F(0))
        self.assertGreater(upload(7,Case((A,B),2,False,False,False),f),20)
        self.assertEqual(download(1,f,f),9)
        self.assertGreater(download(1,f,f[::-1]),9)
        with self.assertRaises(ValueError):
            Reader(b"").forecast()

    def test_route(self):
        x = Case((A,),1,False,False,False)
        items = [(i,i,x) for i in range(3)]
        edges,stats = candidates(items,"batch")
        self.assertEqual(len(edges),3)
        prior = [tuple(F(i==j) for j in range(3)) for i in range(3)]
        for bill,floor,now in route(items,edges,prior,dict(up=40),"ring").values():
            self.assertGreater(floor,0)
            for y in prior:
                reduction = sum(dot(sub(a,y),sub(a,y))-dot(sub(b,y),sub(b,y)) for a,b in zip(prior,now))
                self.assertGreaterEqual(reduction,floor)
        self.assertEqual(candidates([(0,0,x),(0,1,x)],"fixed")[0],[])
