import struct
import unittest
from fractions import Fraction as Q
from last_row_bound import FixedBEnvelope, N, sqrt_up


def f32(x):
    return Q.from_float(struct.unpack('<f', struct.pack('<f', float(x)))[0])


class BoundControls(unittest.TestCase):
    def test_directed_square_root_across_exponents(self):
        for x in (Q(0), Q(1, 1 << 298), Q(2, 3), Q(4), Q(1 << 256, 3)):
            upper = sqrt_up(x)
            self.assertGreaterEqual(upper * upper, x)
            self.assertLess((upper - Q(1, 1 << 80)) ** 2, x) if upper else None

    def test_real_f32_corner_candidates_below_all_claimed_bounds(self):
        parent = (Q(0),) * N
        current = (f32(.1),) + parent[1:]
        b = Q(1, 2)
        gs = [(f32(1 - j / 8),) + parent[1:] for j in range(7)]
        scores = [f32(g[0] + f32(b * f32(current[0] * g[0]))) for g in gs]
        envelope = FixedBEnvelope(parent, b, current, b, Q(1), Q(1, 4))
        result = envelope.row(gs, scores)
        self.assertTrue(result['all_six_strict'])
        for a in (Q(-1, 2), Q(-1, 4), Q(0), Q(1, 4), Q(1, 2)):
            actual = [f32(g[0] + f32(b * f32(a * g[0]))) for g in gs]
            for p in result['pairs']:
                self.assertLessEqual(p['fixed_B_F32_gap_lower'], actual[0] - actual[p['rival']])

    def test_possible_flip_and_unbounded_input_are_not_certificates(self):
        zero = (Q(0),) * N
        gs = [(Q(1 - j, 8),) + zero[1:] for j in range(7)]
        scores = [g[0] for g in gs]
        large = FixedBEnvelope(zero, Q(1, 2), zero, Q(1, 2), Q(1), Q(2))
        self.assertFalse(large.row(gs, scores)['all_six_strict'])
        # The admissible weight -1, reached from +1 with radius2, flips order.
        self.assertNotEqual(max(range(7), key=lambda i: scores[i]),
                            max(range(7), key=lambda i: -scores[i]))
        gs[0] = (Q(1 << 20),) + zero[1:]
        with self.assertRaises(ValueError):
            large.row(gs, scores)


if __name__ == '__main__':
    unittest.main()
