"""Check independent oracle invariants and the finite workload contract."""

import random
import unittest

from reference import I64_MAX, I64_MIN, U64_MAX, native_cases, oracle


class SelectorReferenceTests(unittest.TestCase):
    def test_reserved_delivery_and_unsigned_sum(self):
        self.assertEqual(oracle(U64_MAX, U64_MAX, [1] * 4, -1, [1, 2, 3, 4]), -1)
        self.assertEqual(oracle(0, 1, [0] * 4, I64_MIN, [I64_MAX] * 4), -1)
        self.assertEqual(oracle(8, 7, [1, 2, 0, 5], 0, [3, 99, 2, 100]), 0)

    def test_signed_extremes_and_ties(self):
        self.assertEqual(oracle(10, 2, [1] * 4, I64_MAX, [I64_MAX] * 4), -1)
        self.assertEqual(oracle(10, 2, [1] * 4, I64_MIN, [I64_MAX] * 4), 0)
        self.assertEqual(oracle(2, 1, [2, 1, 1, 1], -2, [10, 5, 5, 4]), 1)

    def test_frozen_native_cases_and_random_optimality(self):
        self.assertEqual(len(native_cases()), 512)
        rng = random.Random(13967)
        for _ in range(10000):
            budget, reserve = rng.getrandbits(64), rng.getrandbits(64)
            costs = [rng.getrandbits(64) for _ in range(4)]
            q = [rng.randrange(I64_MIN, I64_MAX + 1) for _ in range(5)]
            selected = oracle(budget, reserve, costs, q[0], q[1:])
            selected_q = q[0] if selected == -1 else q[selected + 1]
            self.assertIn(selected, [-1, 0, 1, 2, 3])
            self.assertGreaterEqual(selected_q, q[0])
            if selected >= 0:
                self.assertLessEqual(costs[selected] + reserve, budget)
            for i in range(4):
                if costs[i] + reserve <= budget:
                    self.assertGreaterEqual(selected_q, q[i + 1])
                    if selected_q == q[i + 1]:
                        self.assertLessEqual(selected, i)


if __name__ == "__main__":
    unittest.main()
