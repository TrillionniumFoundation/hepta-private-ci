import unittest

import numpy as np

import temporal_budget as b
from temporal import reference


class BudgetTests(unittest.TestCase):
    def test_exact_capacity_range_and_tie_order(self):
        full = np.full(64, b.Q, dtype=np.int64)
        for dense in (True, False):
            packet = b.encode(full, dense)
            self.assertEqual(len(packet), 32)
            expected = full.copy()
            if not dense:
                expected[12:] = 0
            np.testing.assert_array_equal(b.decode(packet, dense), expected)
            self.assertEqual(b.encode(b.decode(packet, dense), dense), packet)
        self.assertEqual(b.encode(np.zeros(64, dtype=np.int64)), bytes(32))

    def test_decode_rejects_bad_count_padding_zero_duplicate_and_unsorted_slots(self):
        for count, first, second in ((13, 0, 0), (0, 1, 0), (1, 0, 0), (2, 1, 1), (2, 65537, 1)):
            word = (count << 252) | (first << 231) | (second << 210)
            with self.assertRaises(ValueError):
                b.decode(word.to_bytes(32, "big"))
        with self.assertRaises(ValueError):
            b.decode(bytes(31))

    def test_residual_transmits_only_largest_magnitudes_with_both_signs(self):
        x = np.arange(64, dtype=np.int64) % 2
        r = np.arange(1, 65, dtype=np.int64) * 110000
        history = x * b.Q + (1 - 2 * x) * r
        packet, recovered, sent = b.transmit("residual15", x, None, None, history)
        self.assertEqual(sent, 12)
        np.testing.assert_array_equal(np.flatnonzero(b.decode(packet)), np.arange(52, 64))
        self.assertLessEqual(np.max(np.abs(history[-12:] - recovered[-12:])), 129)
        np.testing.assert_array_equal(recovered[:52], x[:52] * b.Q)

    def test_roundtrip_episode_reset_and_no_future_dependence(self):
        first = np.arange(64) % 2
        stream = [first, 1 - first, first]
        packet = {"episodes": [{"features": stream}, {"features": stream[:2]}]}
        a, _, d, _ = reference(packet, True)
        stats, extra = b.roundtrip(packet, {"trace": a / b.Q, "dense_ema": d / b.Q})
        for mode in b.PACKETS:
            self.assertEqual(stats[mode]["bytes"], 5 * 32)
            np.testing.assert_array_equal(extra[mode][:2], extra[mode][3:])

    def test_group_separation_at_both_levels(self):
        groups = np.repeat(np.arange(13), np.arange(1, 14))
        seen = []
        for train, test in b.folds(np.arange(len(groups)), groups, 4):
            self.assertFalse(set(groups[train]) & set(groups[test]))
            seen.extend(test)
            for fit, valid in b.folds(train, groups, 3):
                self.assertFalse(set(groups[fit]) & set(groups[valid]))
                self.assertEqual(set(fit) | set(valid), set(train))
        self.assertEqual(sorted(seen), list(range(len(groups))))

    def test_choice_weights_tasks_not_folds(self):
        scores = {"a": [np.ones(1), np.zeros(3)], "b": [np.full(1, 0.4), np.full(3, 0.4)]}
        self.assertEqual(b.choose(scores, ("a", "b")), "b")


if __name__ == "__main__":
    unittest.main()
