import struct
import unittest
from fractions import Fraction as Q
from joint_factor_bound import JointFactorEnvelope, N, BMIN, BMAX, AMAX, U, TAU


def f32(x):
    return Q.from_float(struct.unpack('<f', struct.pack('<f', float(x)))[0])


class JointFactorControls(unittest.TestCase):
    def test_both_signs_and_factor_box_corners_against_actual_f32_path(self):
        zero = (Q(0),) * N
        current = (Q(1, 8),) + zero[1:]
        gs = [(Q(8-j, 8),) + zero[1:] for j in range(7)]
        scores = [f32(g[0] + f32(Q(1, 2) * f32(current[0] * g[0]))) for g in gs]
        env = JointFactorEnvelope(zero, Q(1, 2), current, Q(1, 2), Q(1), Q(1, 4))
        result = env.row(gs, scores)
        self.assertTrue(result['all_six_strict'])
        for b in (-BMAX, Q(-1), -BMIN, BMIN, Q(1), BMAX):
            for v in (Q(-1, 4), Q(-1, 8), Q(0), Q(1, 8), Q(1, 4)):
                a = v / b
                self.assertEqual(f32(a), a)
                self.assertLessEqual(abs(a), AMAX)
                self.assertLessEqual(abs(f32(Q(1) + f32(b*a))-1), Q(1,4))
                actual = [f32(g[0] + f32(b * f32(a * g[0]))) for g in gs]
                for pair in result['pairs']:
                    self.assertLessEqual(pair['joint_factor_F32_gap_lower'], actual[0]-actual[pair['rival']])

    def test_subnormal_factor_daz_at_largest_candidate_b_is_enclosed(self):
        # Independent scalar DAZ examples. The normal B is not flushed.
        for b in (-BMAX, -BMIN, BMIN, BMAX):
            for a in (Q(1, 1 << 149), TAU-Q(1, 1 << 149), -TAU+Q(1, 1 << 149)):
                exact = a*b
                daz_product = Q(0)
                self.assertLessEqual(abs(daz_product-exact), U*abs(exact)+(BMAX+4)*TAU)

    def test_possible_flip_is_inconclusive_and_extreme_feature_rejected(self):
        zero = (Q(0),) * N
        gs = [(Q(8-j, 8),) + zero[1:] for j in range(7)]
        scores = [g[0] for g in gs]
        env = JointFactorEnvelope(zero, Q(1,2), zero, Q(1,2), Q(1), Q(2))
        self.assertFalse(env.row(gs, scores)['all_six_strict'])
        # B=1, A=-2 changes the base row from +1 to -1 and obeys radius2.
        actual = [f32(g[0]+f32(Q(1)*f32(Q(-2)*g[0]))) for g in gs]
        self.assertNotEqual(max(range(7), key=lambda i:scores[i]), max(range(7), key=lambda i:actual[i]))
        gs[0] = (Q(1 << 40),) + zero[1:]
        with self.assertRaises(ValueError):
            env.row(gs, scores)


if __name__ == '__main__':
    unittest.main()
