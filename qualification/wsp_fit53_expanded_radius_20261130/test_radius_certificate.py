import math
import unittest
from fractions import Fraction as F
import radius_certificate as C


class RadiusDomainTests(unittest.TestCase):
    def test_dense_box_and_strict_dual_cover_fixed_factor(self):
        q=[1.0]*147
        r=C.certify(q,F(30),F(147,4))
        self.assertEqual(r['status'],'FIXED_FACTOR_EXCLUDED')
        self.assertTrue(r['test_ball_inside_original_coordinate_envelope'])
        self.assertTrue(r['all_hidden_rows_uniform_finite_guard'])
        self.assertTrue(r['all_radii_below_sqrt_2L_excluded'])
        self.assertFalse(r['source_authenticated'])
        self.assertFalse(r['feasibility_at_critical_or_larger_radius'])

    def test_narrow_box_refuses_even_with_positive_dual_margin(self):
        q=[2.0]+[0.0]*146
        r=C.certify(q,F(3,4),F(1))
        self.assertFalse(r['test_ball_inside_original_coordinate_envelope'])
        self.assertFalse(r['test_ball_excluded'])
        self.assertFalse(r['all_radii_below_sqrt_2L_excluded'])

    def test_equality_is_not_a_strict_exclusion(self):
        radius=F(147,4)
        r=C.certify([1.0]*147,C.FACTOR**2*radius/2,radius)
        self.assertTrue(r['test_ball_inside_original_coordinate_envelope'])
        self.assertFalse(r['test_ball_excluded'])
        self.assertEqual(r['status'],'NO_UPGRADE')

    def test_finite_source_guard_is_a_required_gate(self):
        v=float.fromhex('0x1.fffffffffffffp+1023')
        q=[v]*147;radius=147*F(v)**2/4
        r=C.certify(q,radius,radius)
        self.assertTrue(r['test_ball_inside_original_coordinate_envelope'])
        self.assertFalse(r['all_hidden_rows_uniform_finite_guard'])
        self.assertFalse(r['test_ball_excluded'])

    def test_word_and_parent_identity_rejection(self):
        for q in ([True]+[1.0]*146,[math.inf]+[1.0]*146,[math.nan]+[1.0]*146,[1.0]*146):
            with self.subTest(first=q[0]):
                with self.assertRaises(ValueError):C.certify(q,F(30),F(147,4))
        with self.assertRaises(ValueError):C.certify([1.0]*147,F(30),F(1))


if __name__=='__main__':unittest.main()
