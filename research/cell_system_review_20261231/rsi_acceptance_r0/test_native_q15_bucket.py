"""Diagnostics for the separately versioned conservative, shift-free gate."""
from fractions import Fraction as F
import random
import unittest
from .native_q15 import MAX_N, SCALE, WORD_MAX, reference as exact_reference
from .native_q15_bucket import bucket_bits, core_program, prepare, reference
from .reference import FrozenGate, PairedInterval, evaluate
from .test_native_q15 import interpret


class BucketQ15Tests(unittest.TestCase):
    def test_reachable_bucket_transitions_and_acceptance_equalities(self):
        for t, comparisons, k in ((3, 1, 8), (1, 7, 16), (13, 18, 16),
                                   (40, 2, 32), (3916, 14, 32), (2675, 30, 43)):
            q = 20 * t * (t + 1) * comparisons
            self.assertEqual(bucket_bits(q), k)
            self.assertGreaterEqual(k, (q - 1).bit_length())
            for offset, answer in ((-1, 0), (0, 1), (1, 1)):
                self.assertEqual(reference((t, comparisons, 6 * k, 3 * k * SCALE + offset, 0)),
                                 {"status": "returned", "values": [answer]})

    def test_expected_extra_conservatism(self):
        words = (1, 1, 4, 6 * SCALE, 0)
        self.assertEqual(reference(words)["values"], [0])
        self.assertEqual(exact_reference(words + (6,))["values"], [1])

    def test_domain_rejects_and_guard_traps(self):
        for column, limit in enumerate((65535, 64, MAX_N, 96 * SCALE, 2 * SCALE)):
            for value in (limit + 1, 1 << 63, WORD_MAX):
                row = [1, 1, 48, 24 * SCALE, 0]
                row[column] = value
                self.assertEqual(reference(row), {"status": "trapped"})
        for column in range(3):
            row = [1, 1, 48, 24 * SCALE, 0]
            row[column] = 0
            self.assertEqual(reference(row), {"status": "trapped"})
        for row in ((True, 1, 1, 0, 0), (1, 1, 1, -1, 0), (1, 1, 1, 0, 1 << 64), (1,)):
            with self.assertRaises(ValueError):
                reference(row)

    def test_complete_prepare_and_quantization(self):
        gate = FrozenGate(1, 1, 4, F(1, 20), F(-1) + F(1, 4 * SCALE))
        rows = [PairedInterval(str(i), F(1, 2) - F(1, 4 * SCALE), F(1)) for i in range(4)]
        self.assertEqual(prepare(gate, rows), (1, 1, 4, 6 * SCALE - 4, 1))
        for invalid in (rows[:-1], [rows[0]] * 4):
            with self.assertRaises(ValueError):
                prepare(gate, invalid)

    def test_core_and_all_workload_acceptances_imply_exact_gate(self):
        from .build_native_q15_bucket import workload
        program, cases = core_program(), workload()["cases"]
        allowed = {"const", "int.sub.checked", "int.mul.wrap", "int.add.wrap",
                   "compare.gt", "compare.ge", "select"}
        self.assertLessEqual({o["op"] for o in program["functions"][0]["blocks"][0]["ops"]}, allowed)
        self.assertEqual(len(cases), 512)
        self.assertEqual(len({tuple(c["arguments"]) for c in cases}), 512)
        for case in cases:
            self.assertEqual(interpret(program, case["arguments"]), case["expected"])
            if case["expected"].get("values") == [1]:
                t, comparisons, _, _, _ = case["arguments"]
                k = (20 * t * (t + 1) * comparisons - 1).bit_length()
                self.assertEqual(exact_reference(case["arguments"] + [k])["values"], [1])

    def test_random_acceptance_implies_original_rational_gate(self):
        rng, accepted = random.Random(2027010204), 0
        for _ in range(100):
            t, comparisons, n = rng.randint(1, 65535), rng.randint(1, 64), rng.randint(128, 512)
            minimum = F(rng.randint(-64, -32), 64)
            gate = FrozenGate(t, comparisons, n, F(1, 20), minimum)
            rows = [PairedInterval(str(i), F(rng.randint(-64, 64), 64), F(1)) for i in range(n)]
            if reference(prepare(gate, rows))["values"] == [1]:
                accepted += 1
                self.assertTrue(evaluate(gate, rows)["numerical_inequality_accepts"])
        self.assertGreater(accepted, 10)


if __name__ == "__main__":
    unittest.main()
