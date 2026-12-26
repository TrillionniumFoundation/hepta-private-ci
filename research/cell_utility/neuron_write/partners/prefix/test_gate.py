from collections import Counter
from unittest import TestCase
from ...scope.registry import Request,scope_table
from .gate import Catalog,workspace,conflict,symbolic,INTRO,BINS


def example():
    t = "{} is a"
    return Catalog([Request(i,t.replace("{}","item"+str(i)),t,"item"+str(i),"p",12,34)
                   for i in range(384)],scope_table({t:["p"]}),"test",0)


class Gates(TestCase):
    def test_appearance(self):
        catalog = example()
        original = "item14 is a"
        a,hits = catalog.route(original,1)
        self.assertEqual(a["member"],38)
        self.assertEqual(a["prefix"],-1)
        self.assertEqual(a["shift"],-1)
        b,other = catalog.route(INTRO+original,1)
        self.assertTrue(all(b[k]==38 for k in ("clause","member","prefix","space48")))
        self.assertEqual(hits[1][2],other[1][2])
        self.assertEqual(symbolic(catalog,1,hits),b)
        c,_ = catalog.route("perhaps "+original,0)
        self.assertEqual(c["member"],c["prefix"])
        self.assertEqual((c["space48"],c["clause"]),(-1,-1))
        self.assertEqual(catalog.route(original+" dog",1)[1],{})

    def test_balance(self):
        for e in range(8):
            for n,z in workspace("abc",e).items():
                self.assertIn(n,BINS)
                self.assertEqual(Counter(z),dict.fromkeys(range(n),48//n))

    def test_ambiguity(self):
        self.assertEqual(conflict([("a",0),("a",1),("b",1),("b",1),("a",1)]),
                         dict(distinct=2,mixed=1,errors=1))
