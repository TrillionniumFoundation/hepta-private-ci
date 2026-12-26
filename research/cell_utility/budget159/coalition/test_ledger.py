from fractions import Fraction as F
from unittest import TestCase
from ..dominance.bounds import bounds
from ..dominance.test_numeric import pmf,Exact
from .ledger import Ledger,attribution


class Accounting(TestCase):
    def test_sparse(self):
        a,b,c = pmf([-1,0,1]),pmf([1,2,3,5,-1],2),pmf([-2,4,6],3)
        t = dict(a=a,b=b,c=c)
        s = Ledger()
        s.apply("a",{1:"b",255:"c"},t,Exact)
        s.apply("c",{255:"b"},t,Exact)
        s.apply("b",{1:"c",2:"a"},t,Exact)
        boxes = s.totals()
        for k,p in ((0,[a,c,b]),(1,[b,c,c]),(2,[a,c,a]),(255,[c,b,b])):
            self.assertEqual(boxes[k],bounds(p,Exact))
        self.assertEqual(s.changed[255],2)

    def test_efficiency(self):
        val = [F(3*int(i&3==3)-2*int(i&4!=0)) for i in range(256)]
        eps = F(1,10**23)
        d = attribution([(x-eps,x+eps) for x in val],list(map(float,val)))
        self.assertEqual([p["shapley_sign"] for p in d["players"]],[1,1,-1,0,0,0,0,0])
        self.assertEqual([p["shapley"] for p in d["players"]][:3],[1.5,1.5,-2])
        self.assertEqual(d["marginals"]["gain"],128)
        self.assertEqual(d["marginals"]["loss"],128)
        self.assertEqual(d["marginals"]["unresolved"],768)
        self.assertAlmostEqual(sum(p["shapley"] for p in d["players"]),1)

    def test_previous(self):
        from .run import read,HERE
        j = read(HERE,"checkpoints.json")
        self.assertEqual(len(set(j["edited"])),255)
        self.assertLess(j["duplicate_max"],1.e-12)
        self.assertEqual(j["proxy"][0],0)
        self.assertEqual(read(HERE,"exposed.json")["original_actor_trees"],1024)
