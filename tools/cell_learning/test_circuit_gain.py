"""Finite algebraic and delayed-execution checks, not a general Cell proof."""

import unittest
from fractions import Fraction as F

if __package__:
    from .circuit_gain import check_declared_circuit_gain
else:
    from circuit_gain import check_declared_circuit_gain


class CircuitGainTests(unittest.TestCase):
    def test_weighted_composition_accepts_large_one_way_gain(self):
        result = check_declared_circuit_gain([[0, 2], [F(1, 8), 0]], [4, 1])
        self.assertEqual((result.row_gains, result.alpha), ((F(1, 2), F(1, 2)), F(1, 2)))
        with self.assertRaises(ValueError):
            check_declared_circuit_gain([[0, 2], [F(1, 8), 0]], [1, 1])

    def test_feedback_edge_can_break_strict_bound(self):
        with self.assertRaises(ValueError):
            check_declared_circuit_gain([[0, 2], [F(1, 2), 0]], [2, 1])
        with self.assertRaises(ValueError):
            check_declared_circuit_gain([[1]], [1])

    def test_disturbance_and_schedule(self):
        result = check_declared_circuit_gain([[F(3, 4)]], [1])
        self.assertEqual(result.disturbance_floor(F(1, 100)), F(1, 25))
        self.assertEqual(result.epoch_steps(2, 3), 5)
        for delay, window in [(True, 1), (0, False), (-1, 1), (0, 0), (1_000_001, 1)]:
            with self.subTest(delay=delay, window=window), self.assertRaises(ValueError):
                result.epoch_steps(delay, window)
        with self.assertRaises(ValueError):
            result.disturbance_floor(-1)

    def test_exact_type_shape_and_resource_rejections(self):
        bad = [([], []), ([[0]], [0]), ([[0]], [-1]), ([[0, 1]], [1]),
               ([[0], [0]], [1, 1]), ([[-1]], [1]), ([[True]], [1]),
               ([[0.1]], [1]), ([[F(1, 2)]], [True]), ([[0]], [1 << 257]),
               ([[F(1, 1 << 257)]], [1]), ([[0]] * 65, [1] * 65)]
        for matrix, weights in bad:
            with self.subTest(matrix=str(matrix)[:100], weights=str(weights)[:100]):
                with self.assertRaises((ValueError, TypeError)):
                    check_declared_circuit_gain(matrix, weights)
        def never_consume():
            raise AssertionError("must reject generator before consumption")
            yield 0
        with self.assertRaises(ValueError):
            check_declared_circuit_gain(never_consume(), [1])

    def test_delayed_fair_schedule_contracts_at_epoch_bound(self):
        matrix = [[F(1, 4), F(1, 8)], [F(1, 16), F(1, 2)]]
        bound = check_declared_circuit_gain(matrix, [1, 1])
        delay, window = 2, 2
        history = [[F(3), F(-2)]]
        epoch = bound.epoch_steps(delay, window)
        norm = lambda x: max(abs(v) for v in x)
        m0 = norm(history[0])
        for t in range(48):
            current = history[-1].copy()
            i = t % 2
            current[i] = sum(matrix[i][j] * history[max(0, t - ((t + j) % (delay + 1)))][j] for j in range(2))
            history.append(current)
            if (t + 1) % epoch == 0:
                epoch_index = (t + 1) // epoch
                delayed_max = max(norm(x) for x in history[max(0, t + 1 - delay):t + 2])
                self.assertLessEqual(delayed_max, bound.alpha ** epoch_index * m0)

    def test_constant_disturbance_bound_is_attained(self):
        alpha, error = F(3, 4), F(1, 100)
        bound = check_declared_circuit_gain([[alpha]], [1])
        floor = bound.disturbance_floor(error)
        self.assertEqual(alpha * floor + error, floor)
        x = F(1)
        for step in range(32):
            x = alpha * x + error
            self.assertEqual(x, alpha ** (step + 1) + (1 - alpha ** (step + 1)) * floor)

    def test_missing_fairness_and_reset_are_outside_claim(self):
        # A forgotten coordinate persists even though the declared map contracts.
        bound = check_declared_circuit_gain([[F(1, 2), 0], [0, F(1, 2)]], [1, 1])
        x = [F(1), F(1)]
        for _ in range(16):
            x[0] /= 2
        self.assertEqual(max(x), 1)
        self.assertGreater(max(x), bound.alpha ** 8)
        # A threshold reset can violate any proposed finite local gain bound.
        reset = lambda v: v if v < 1 else F(0)
        eps = F(1, 1_000_000)
        self.assertGreater(abs(reset(1 - eps) - reset(1 + eps)), 100 * (2 * eps))


if __name__ == "__main__":
    unittest.main()
