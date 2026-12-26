from fractions import Fraction as F
import unittest

from wsp26_review import verify_tail


class Tail(unittest.TestCase):
    def test_discrete_excess(self):
        # Probability 1/50 at loss 3, 1/25 at 1 and the rest at 0. Tail is 1/20.
        row=dict(mean="-1/10",risk="9/5",calls="0",J="-11/20",eta="1",
                 hinge="1/25",tail_mass_strict="1/50",tail_mass_weak="3/50")
        _,v=verify_tail(row)
        self.assertEqual(v,dict(cut_atom=F(1,25),take_fraction=F(3,4),needed_mass=F(3,100),
                               all_equal_atom_bias=-F(2,15),exclude_equal_atom_bias=F(6,5)))
        with self.assertRaisesRegex(ValueError,"threshold"):
            verify_tail(dict(row,tail_mass_weak="1/25"))
        with self.assertRaisesRegex(ValueError,"expected shortfall"):
            verify_tail(dict(row,risk="3"))

    def test_exact_boundary(self):
        v=dict(mean="0",risk="1",calls="0",J="-1/4",eta="1",hinge="0",tail_mass_strict="0",
               tail_mass_weak="1/20")
        self.assertEqual(verify_tail(v)[1]["take_fraction"],1)
        self.assertEqual(verify_tail(dict(v,tail_mass_strict="1/20",tail_mass_weak="1/4"))[1]["take_fraction"],0)
