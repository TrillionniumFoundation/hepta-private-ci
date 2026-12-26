from fractions import Fraction as Q
from unittest import TestCase

from . import fit as f


class Payment(TestCase):
    def trace(self):
        yes=[0]*17
        no=[0]*17
        yes[1]=yes[4]=f.S//4
        no[8]=f.S//2
        return yes,no,0

    def test_costs(self):
        sample=f.measure(self.trace(),f.f.l.exact(63,63),3,1)
        expected=dict(suggest=Q(1,4),initial=Q(5,2),capacity=Q(62,4))
        for key,pair in sample.items():
            self.assertTrue(pair[0]<=expected[key]*f.G<=pair[1])
        v=f.account({"test":sample},1,{"test":[f.G//2]*2})["test"]
        self.assertTrue(v["sent"][0]<=Q(42,4)*f.G<=v["sent"][1])

    def test_contamination(self):
        gate={"independent":[f.G//8]*2,"sizes":[f.G//2]*2}
        self.assertEqual(f.worst(gate,f.D//2),[3*f.G//4]*2)
        self.assertEqual(f.worst(gate,f.D),f.ONE)

    def test_no_overlap(self):
        with self.assertRaises(ArithmeticError):
            f.measure(self.trace(),f.f.l.exact(63,63),16,1)
