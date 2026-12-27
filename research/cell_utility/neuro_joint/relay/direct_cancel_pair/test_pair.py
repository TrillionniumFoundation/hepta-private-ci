import unittest
from fractions import Fraction as F
from itertools import product
from .solve import solve,GOAL
from .bound import verify,counts,ordered,matrix
from .outcomes import proposals,synthetic_value,play,integrate,ARMS


class Test(unittest.TestCase):
    def test_feasible(self):
        for base in (False,True):
            prior = (F(1,5),F(0),F(4,5)) if base else (F(1,5),F(1,5),F(3,5))
            for m in (1,2,3,4):
                p = F(1,20)
                arms = proposals(prior,base,m,p)
                for name,offer in arms.items():
                    values = []
                    for world in product(range(3),repeat=m):
                        states = list(integrate(prior,offer,world))
                        self.assertEqual(sum(w for w,n,q in states),1)
                        trace,forecast = play(prior,m,offer,9,world.__getitem__)
                        self.assertEqual(len(trace),len(set(i for i,z in trace)))
                        self.assertIn((len(trace),forecast),[(n,q) for w,n,q in states])
                        values.append(synthetic_value(prior,base,offer,world,p))
                    self.assertEqual(min(values),max(0,offer["lower"]))
                    self.assertLessEqual(offer["upper"]-offer["lower"],GOAL)

    def test_strict(self):
        prior = F(1,10),F(1,5),F(7,10)
        v = solve(prior,False,3,F(1,20))
        self.assertLess(max(v["one"]["upper"],v["two"]["upper"]),0)
        self.assertGreater(v["adaptive"]["lower"],F(5,1000))
        a,b = v["adaptive"]["policy"][0]
        self.assertTrue(0<a<1 and b==0)

    def test_triples(self):
        for m in range(2,7):
            self.assertEqual(matrix(m),tuple(ordered(m,v) for v in counts(m)))

    def test_grid(self):
        for m in (2,3,4):
            for base in (False,True):
                for i in range(6):
                    for j in range(1 if base else 6-i):
                        prior = (F(i,5),F(j,5),F(5-i-j,5))
                        for p in map(F,("0","1/100","1/20","1/10")):
                            arms = solve(prior,base,m,p)
                            self.assertTrue(arms["adaptive"]["lower"]>=max(arms[s]["lower"] for s in ("one","two")))
                            for r in arms.values():
                                self.assertTrue(r["lower"]<=r["upper"]<=r["lower"]+GOAL)
