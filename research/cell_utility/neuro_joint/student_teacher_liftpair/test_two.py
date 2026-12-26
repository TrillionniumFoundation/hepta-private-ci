from fractions import Fraction as Q
import unittest

from . import proof as b
from . import measure as m


class TestTwo(unittest.TestCase):
    def test_separation(self):
        filters=b.enumerate_filters()
        self.assertEqual([k for k,v in filters.items() if Q(v["gap"])>0],["1110"])
        self.assertEqual(b.SIZE_ZERO,Q(21193,25000))
        self.assertEqual(b.SIZE_ONE,Q(891,1000))
        self.assertEqual(b.failures()["copied_alt"],"41/50")

    def test_reconstruction(self):
        for mode in b.MODES:
            data=b.witness(mode)
            conditional=list(map(Q,data["conditional"]))
            self.assertEqual(sum(conditional),1)
            for tag in ("null","alt"):
                full=list(map(Q,data[tag]))
                compressed=sum(full[:3])
                self.assertEqual([compressed*t for t in conditional]+[1-compressed],full)
                u=list(map(Q,data[tag+"_first"]))
                v=list(map(Q,data[tag+"_last"]))
                self.assertTrue(all(Q(9,10)<=t<=1 for t in u))
                self.assertTrue(all(0<=t<=Q(1,10) for t in v))
                prob=b.P0 if tag=="null" else b.P1
                self.assertEqual(list(b.mixture(prob,u,v)),full)

    def test_adjacent(self):
        for mode in b.MODES:
            alt=b.SIZE_ONE if mode=="worst" else Q(91,100)
            for random in (False,True):
                n=10
                k,mass,edge,d=b.a.critical(b.SIZE_ZERO,n)
                coin=(b.a.ALPHA*d-mass)/edge if random else Q(0)
                okay,next_mass,scale=b.a.upper(alt,n,k)
                chance=(okay+coin*next_mass)/scale
                sample=dict(n=n,cut=k,power=b.a.enclosing(chance),adjacent=b.a.enclosing(coin))
                value,gain=m.gain(sample,alt,random)
                self.assertEqual(value,Q(47,100)*chance-Q(1,50))
                self.assertEqual(value-gain,Q(37,100))
