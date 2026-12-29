"""Counterexamples and exact boundary regressions for asynchronous Cell bounds."""

from fractions import Fraction
import unittest

from gain_bounds import GainBound, GainMode, check_trace, rational


class GainBoundTests(unittest.TestCase):
    def test_weighted_norm_allows_large_unweighted_row_sum(self):
        bound = GainBound([2, 1], [GainMode([[0, "3/2"], ["1/10", 0]], [0, 0])],
                          "3/4", max_delay=0, sweep_steps=1)
        result = check_trace(bound, [[2, 1]], [[0, [0, 1], [[0, 0], [0, 0]],
                                               ["3/2", "1/5"]]])
        self.assertEqual(result["final_envelope"], "3/4")
        self.assertEqual(result["final_normalized_error"], "3/4")

    def test_separately_nilpotent_switches_are_not_jointly_admitted(self):
        modes = [GainMode([[0, 2], [0, 0]], [0, 0]),
                 GainMode([[0, 0], [2, 0]], [0, 0])]
        # Each matrix squares to zero; their two-step product has gain four.
        with self.assertRaisesRegex(ValueError, "common weighted contraction"):
            GainBound([1, 1], modes, "3/4", max_delay=0, sweep_steps=1)

    def test_rejects_signed_error_gain(self):
        with self.assertRaisesRegex(ValueError, "signed weights"):
            GainBound([1], [GainMode([["-1/2"]], [0])], "1/2",
                      max_delay=0, sweep_steps=1)

    def test_rejects_missing_contraction_and_negative_disturbance(self):
        for q, noise in [(1, 0), ("-1/2", 0), ("1/2", -1)]:
            with self.subTest(q=q, noise=noise), self.assertRaises(ValueError):
                GainBound([1], [GainMode([[0]], [noise])], q,
                          max_delay=0, sweep_steps=1)

    def test_exact_parser_rejects_resource_amplifying_notation(self):
        for value in (True, 0.25, "1e999999999999999999", "1e-9999999999999999",
                      "1/0", "nan", "1.25", "1_000", " 1/2", "9" * 81, 1 << 256):
            with self.subTest(value=value), self.assertRaises(ValueError):
                rational(value)
        self.assertEqual(rational("-12/48"), Fraction(-1, 4))

    def test_public_envelope_rejects_inexact_or_negative_initial_error(self):
        bound = GainBound([1], [GainMode([["1/2"]], [0])], "1/2",
                          max_delay=0, sweep_steps=1)
        for value in (-1, Fraction(-1, 2), 1.25, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                bound.envelope(value, 1)
        self.assertEqual(bound.envelope("3/2", 1), Fraction(3, 4))
        # Derived ratios may be wider than each individual 256-bit input.
        self.assertEqual(bound.envelope(Fraction(1 << 300, 3), 1), Fraction(1 << 299, 3))

    def test_initial_history_includes_delayed_high_error(self):
        bound = GainBound([1], [GainMode([["1/2"]], [0])], "1/2",
                          max_delay=1, sweep_steps=1)
        result = check_trace(bound, [[8], [0]], [[0, [0], [[1]], [4]]])
        self.assertEqual(result["initial_excess"], "8")
        self.assertEqual(result["final_envelope"], "8")
        with self.assertRaisesRegex(ValueError, "initial delay window"):
            check_trace(bound, [[0]], [[0, [0], [[1]], [4]]])

    def test_zero_contraction_flushes_delayed_initial_history(self):
        bound = GainBound([1], [GainMode([[0]], [2])], 0,
                          max_delay=1, sweep_steps=2)
        events = [[0, [], [[0]], [10]], [0, [0], [[1]], [2]],
                  [0, [], [[1]], [2]], [0, [0], [[0]], [2]]]
        result = check_trace(bound, [[10], [10]], events)
        self.assertEqual(result["final_envelope"], "2")
        self.assertEqual(bound.envelope(8, 0), 10)

    def test_aligned_block_fairness_counterexample_is_rejected(self):
        bound = GainBound([1], [GainMode([["1/2"]], [0])], "1/2",
                          max_delay=1, sweep_steps=2)
        history = [Fraction(1), Fraction(1)]
        events = []
        for time in range(15):
            active = time % 4 in (0, 3)
            nxt = history[-2] / 2 if active else history[-1]
            events.append([0, [0] if active else [], [[1]], [nxt]])
            history.append(nxt)
        self.assertEqual(history[-1], Fraction(1, 16))
        self.assertEqual(bound.envelope(1, 15), Fraction(1, 32))
        with self.assertRaisesRegex(ValueError, "sliding-window update fairness"):
            check_trace(bound, [[1], [1]], events)

    def test_rounding_residual_must_be_in_disturbance(self):
        without = GainBound([1], [GainMode([["1/65536"]], [0])], "1/2",
                            max_delay=0, sweep_steps=1)
        with self.assertRaisesRegex(ValueError, "transition exceeds"):
            check_trace(without, [[1]], [[0, [0], [[0]], [1]]])
        with_rounding = GainBound([1], [GainMode([["1/65536"]], [1])], "1/2",
                                 max_delay=0, sweep_steps=1)
        self.assertEqual(check_trace(with_rounding, [[1]], [[0, [0], [[0]], [1]]])[
            "final_normalized_error"], "1")

    def test_corrupted_transition_hold_delay_and_update_set_are_rejected(self):
        bound = GainBound([1], [GainMode([["1/2"]], [0])], "1/2",
                          max_delay=0, sweep_steps=2)
        for event, message in [([0, [0], [[0]], [2]], "transition exceeds"),
                               ([0, [], [[0]], [0]], "inactive coordinate"),
                               ([0, [0], [[1]], [0]], "delay outside"),
                               ([0, [0, 0], [[0]], [0]], "updated coordinates"),
                               ([1, [0], [[0]], [0]], "unknown graph mode")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                check_trace(bound, [[2]], [event])


if __name__ == "__main__":
    unittest.main()
