from fractions import Fraction as Q
from unittest import TestCase
from . import fit as f


class Lattice(TestCase):
    def test_units(self):
        self.assertEqual(f.lattice(0,0),0)
        self.assertEqual(f.lattice(1,0),-f.MAX)
        self.assertEqual(f.lattice(0,1),f.MAX)
        for z in (1,3,571,1024,3000):
            q=f.B**(2*z)
            self.assertEqual(f.lattice(q.denominator,q.numerator),z)
            self.assertEqual(f.lattice(q.numerator,q.denominator),-z)
        self.assertEqual(f.root_up(Q(1,4)),f.R//2)

    def test_flat(self):
        states={j:(j<4,[f.T**2]+[0]*63) for j in range(12)}
        choices,_=f.propose(states)
        pair=[f.mixture(states,p,s) for s,p in zip(choices,(75,95))]
        self.assertEqual(pair[0],pair[1])
        self.assertEqual(f.expectation([0]*64,states),[f.GRID,f.GRID])

    def test_extrema(self):
        for hi in (False,True):
            answer=f.maximum([f.GRID,f.GRID//2],75,hi)
            self.assertEqual(answer,Q(5,8) if hi else Q(1))
