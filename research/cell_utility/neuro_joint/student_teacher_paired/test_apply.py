from fractions import Fraction as Q
from unittest import TestCase
from . import apply as a

I,S,H,O=a.prior.I,a.prior.S,a.prior.H,a.prior.O
G=a.G


class Transfer(TestCase):
    def test_occupancy(self):
        upper={I:Q(-1),S:Q(1,16)}
        row=dict(before=[0,0],after=[G,2*G])
        self.assertEqual(a.ceiling(H,I,row,upper),-G//64)
        self.assertEqual(a.ceiling(O,S,row,upper),G//512)
        self.assertIsNone(a.ceiling(I,H,row,upper))
        self.assertIsNone(a.ceiling(H,I,dict(row,before=[0,1]),upper))

    def test_contradiction(self):
        point={I:Q(-1,4),S:Q(-1,3),H:Q(1,10),O:Q(1,5)}
        evidence=dict(records={I:dict(low=-G,high=-G//2),S:dict(low=-G//8,high=0)})
        low,better,upper,conflict=a.bands(evidence,point)
        self.assertEqual((low[I],better[I],upper[I]),(-1,Q(-1,4),Q(-1,2)))
        self.assertEqual(conflict,{I:True,S:False})
        self.assertEqual(better[S],Q(-1,8))

    def test_all_cuts(self):
        proof=dict(grid=G,records={name:dict(low=-10**8,high=-1) for name in (I,S)},including_good="fixture")
        results=a.tabulate(a.prior.b.read("renewal","results"),a.prior.b.read("invariance","transfer"),proof)
        self.assertEqual(sum(len(v["upper"]) for m in results["tables"].values() for v in m.values()),1560)
        for method in results["tables"].values():
            self.assertEqual(method["hidden_to_sizes"]["upper"][0],0)
