"""Two public manufactured controls. DRAFT: do not run before approval.

The reference is the unchanged previously qualified Fraction/ratio rounder.
These new fixtures are not the old four controls, and contain no private words.
"""
from fractions import Fraction
import json
import time
import unittest

import binary64_literal49 as O
import reference_inner_primal as R

ONE = 1023 << 52
TWO = 1024 << 52
HALF = 1022 << 52
NEG = 1 << 63
MAXIMUM = (2046 << 52) | ((1 << 52) - 1)
MINIMUM_NORMAL = 1 << 52
MAXIMUM_SUBNORMAL = (1 << 52) - 1
CAPACITY_DOTS = 4096


def reference_mul(left, right):
    exact = R.rational_word(left) * R.rational_word(right)
    return R.round_binary64(exact, bool((left ^ right) & NEG))


def reference_dot(h, q):
    # Independent arithmetic implementation: Fraction products and ratio RN.
    p = [reference_mul(x, y) for x, y in zip(h, q)]
    r = []
    for lane in range(8):
        value = p[lane]
        for position in range(lane + 8, 48, 8):
            value = R.add_binary64(value, p[position])
        r.append(value)
    left = R.add_binary64(R.add_binary64(r[0], r[1]),
                          R.add_binary64(r[2], r[3]))
    right = R.add_binary64(R.add_binary64(r[4], r[5]),
                           R.add_binary64(r[6], r[7]))
    value = R.add_binary64(R.add_binary64(left, right), p[48])
    return R.add_binary64(0, value)


def sequential_reference(h, q):
    value = 0
    for x, y in zip(h, q):
        value = R.add_binary64(value, reference_mul(x, y))
    return value


def counts(audit):
    return tuple(audit[key] for key in (
        "multiplications_attempted", "multiplications_completed",
        "additions_attempted", "additions_completed"))


class Controls(unittest.TestCase):
    def test_1_finite_primitives_and_boundaries(self):
        started_cpu, started_wall = time.process_time(), time.monotonic()
        # Hand-known results are compared to both independent implementations.
        cases = [
            ("add", 0, NEG, 0),
            ("add", NEG, NEG, NEG),
            ("add", ONE, ONE | NEG, 0),
            ("add", ONE, 970 << 52, ONE),  # 1 + 2^-53, even tie down
            ("add", ONE + 1, 970 << 52, ONE + 2),  # odd tie up
            ("add", MAXIMUM_SUBNORMAL, 1, MINIMUM_NORMAL),
            ("add", MINIMUM_NORMAL, NEG | 1, MAXIMUM_SUBNORMAL),
            ("add", NEG | 1, 1, 0),
            ("add", MAXIMUM, MAXIMUM, None),
            ("add", NEG | MAXIMUM, NEG | MAXIMUM, None),
            ("mul", 0, NEG | ONE, NEG),
            ("mul", NEG, NEG | ONE, 0),
            ("mul", 1, HALF, 0),
            ("mul", NEG | 1, HALF, NEG),
            ("mul", 3, HALF, 2),
            ("mul", MINIMUM_NORMAL, HALF, 1 << 51),
            ("mul", MAXIMUM_SUBNORMAL, ONE + 1, MINIMUM_NORMAL),
            ("mul", ONE + 1, ONE + 1, ONE + 2),
            ("mul", MAXIMUM, ONE, MAXIMUM),
            ("mul", MAXIMUM, TWO, None),
            ("mul", NEG | MAXIMUM, TWO, None),
        ]
        for operation, a, b, expected in cases:
            actual = O.add_words if operation == "add" else O.mul_words
            reference = R.add_binary64 if operation == "add" else reference_mul
            if expected is None:
                with self.assertRaises(OverflowError):
                    reference(a, b)
                with self.assertRaises(O.OracleError) as caught:
                    actual(a, b)
                self.assertEqual(caught.exception.code, "FINITE_OPERATION_OVERFLOW")
                self.assertEqual(caught.exception.details["ieee_result_word"],
                                 ((a ^ b) & NEG if operation == "mul" else a & NEG)
                                 | (2047 << 52))
            else:
                self.assertEqual(reference(a, b), expected)
                self.assertEqual(actual(a, b), expected)
        # Multiple fixed binades, signs and boundary words. No RNG.
        finite = (0, NEG, 1, NEG | 1, 3, MAXIMUM_SUBNORMAL, MINIMUM_NORMAL,
                  HALF, ONE, ONE + 1, TWO, (1076 << 52),
                  (1 << 63) | (1076 << 52), MAXIMUM, NEG | MAXIMUM)
        compared = 0
        for a in finite:
            for b in finite:
                for actual, reference in ((O.add_words, R.add_binary64),
                                          (O.mul_words, reference_mul)):
                    try:
                        expected = reference(a, b)
                    except OverflowError:
                        with self.assertRaises(O.OracleError) as caught:
                            actual(a, b)
                        self.assertEqual(caught.exception.code, "FINITE_OPERATION_OVERFLOW")
                    else:
                        self.assertEqual(actual(a, b), expected)
                    compared += 1
        for word in ((2047 << 52), NEG | (2047 << 52), (2047 << 52) | 1,
                     (2047 << 52) | (1 << 51)):
            for operation in (O.add_words, O.mul_words):
                for a, b in ((word, ONE), (ONE, word)):
                    with self.assertRaises(O.OracleError) as caught:
                        operation(a, b)
                    self.assertEqual(caught.exception.code, "NONFINITE_INPUT")
        for word in (True, -1, 1 << 64, "0"):
            with self.assertRaises(O.OracleError):
                O.add_words(word, ONE)
        print(json.dumps({
            "control": "finite_primitives_and_boundaries", "status": "PASS",
            "hand_cases": len(cases), "fixed_cross_comparisons": compared,
            "self_cpu_seconds": time.process_time() - started_cpu,
            "wall_seconds": time.monotonic() - started_wall,
            "private_inputs": 0, "numpy_calls": 0,
        }), flush=True)

    def test_2_tree_prefix_and_fixed_public_capacity(self):
        started_cpu, started_wall = time.process_time(), time.monotonic()
        ones = [ONE] * 49
        cases = []
        # Lane tree gives 1; left-to-right fold loses that 1 and gives 0.
        h = [0] * 49
        h[0], h[1], h[8] = 1076 << 52, ONE, NEG | (1076 << 52)
        cases.append((h, ones, ONE))
        self.assertEqual(sequential_reference(h, ones), 0)
        # Seven-add balanced tree gives 0; flat fold over accumulators gives 1.
        h = [0] * 49
        h[0], h[1], h[2], h[3] = 1077 << 52, ONE, NEG | (1077 << 52), ONE
        cases.append((h, ones, 0))
        self.assertEqual(sequential_reference(h, ones), ONE)
        # Product rounding loses -2^-54 before addition. An exact dot or fusing
        # this multiplication with the -1 addition would retain it. This
        # fixture does not exclude every possible use or scheduling of FMA.
        h, q = [0] * 49, [ONE] * 49
        h[0] = ONE | (1 << 25)  # 1 + 2^-27
        q[0] = (1022 << 52) | ((1 << 52) - (1 << 26))  # 1 - 2^-27
        h[1] = NEG | ONE
        exact_dot = sum((R.rational_word(x) * R.rational_word(y)
                         for x, y in zip(h, q)), Fraction(0))
        self.assertEqual(exact_dot, -Fraction(1, 1 << 54))
        self.assertNotEqual(R.round_binary64(exact_dot), 0)
        cases.append((h, q, 0))
        # Pairwise and tail retain -0, while the final positive identity yields +0.
        cases.append(([NEG] * 49, ones, 0))
        h = [0] * 49
        h[48] = ONE
        cases.append((h, ones, ONE))
        for h, q, expected in cases:
            self.assertEqual(reference_dot(h, q), expected)
            audit = {}
            self.assertEqual(O.dot49_words(h, q, audit=audit), expected)
            self.assertEqual(counts(audit), (49, 49, 49, 49))
            self.assertEqual(audit["status"], "RETURNED")
            self.assertEqual(len(audit["product_words"]), 49)
            self.assertEqual(len(audit["accumulator_words"]), 8)
            self.assertEqual(len(audit["balanced_words"]), 7)
        audit = {}
        O.dot49_words([NEG] * 49, ones, audit=audit)
        self.assertEqual(audit["tail_word"], NEG)
        self.assertEqual(audit["result_word"], 0)
        # Failed multiplication preserves precisely its three completed products.
        h, q = [0] * 49, [ONE] * 49
        h[3], q[3] = MAXIMUM, TWO
        audit = {}
        with self.assertRaises(O.OracleError) as caught:
            O.dot49_words(h, q, audit=audit)
        self.assertEqual(caught.exception.code, "FINITE_OPERATION_OVERFLOW")
        self.assertEqual(counts(audit), (4, 3, 0, 0))
        self.assertEqual(audit["phase"], "product")
        self.assertEqual(audit["index"], 3)
        self.assertEqual(audit["product_words"], [0, 0, 0])
        self.assertEqual(caught.exception.prefix, audit)
        # All products are finite, but the very first lane addition overflows.
        h = [0] * 49
        h[0] = h[8] = MAXIMUM
        audit = {}
        with self.assertRaises(O.OracleError) as caught:
            O.dot49_words(h, ones, audit=audit)
        self.assertEqual(counts(audit), (49, 49, 1, 0))
        self.assertEqual(audit["phase"], "lane_add")
        self.assertEqual((audit["index"], audit["lane"]), (8, 0))
        self.assertEqual(audit["accumulator_words"][0], MAXIMUM)
        self.assertEqual(len(audit["product_words"]), 49)
        # Admission rejection has no multiply or add work.
        audit = {}
        with self.assertRaises(O.OracleError):
            O.dot49_words([0] * 48, ones, audit=audit)
        self.assertEqual(counts(audit), (0, 0, 0, 0))
        # Fixed, publicly specified dense operands. This is a timing sample,
        # not a private-domain speed bound or an all-NumPy implementation proof.
        h = [((1020 + i % 7) << 52)
             | (((i + 1) * 0x9E3779B97F4A7) & ((1 << 52) - 1))
             | (NEG if i % 3 == 0 else 0) for i in range(49)]
        q = [((1021 + i % 5) << 52)
             | (((i + 3) * 0xD1B54A32D192D) & ((1 << 52) - 1))
             | (NEG if i % 4 == 0 else 0) for i in range(49)]
        expected = reference_dot(h, q)
        hp, qp = O.prepare49(h), O.prepare49(q)
        self.assertEqual(hp.words, tuple(h))
        with self.assertRaises(AttributeError):
            hp._words = tuple(q)
        h[0] = 0
        self.assertNotEqual(hp.words[0], h[0])  # preparation made a copy
        sample_cpu, sample_wall = time.process_time(), time.monotonic()
        for _ in range(CAPACITY_DOTS):
            self.assertEqual(O.dot49_prepared(hp, qp), expected)
        measured_cpu = time.process_time() - sample_cpu
        measured_wall = time.monotonic() - sample_wall
        print(json.dumps({
            "control": "tree_prefix_and_fixed_public_capacity", "status": "PASS",
            "analytic_dot_fixtures": len(cases),
            "capacity_dots": CAPACITY_DOTS,
            "capacity_multiplications": CAPACITY_DOTS * 49,
            "capacity_additions": CAPACITY_DOTS * 49,
            "capacity_primitives": CAPACITY_DOTS * 98,
            "capacity_self_cpu_seconds": measured_cpu,
            "capacity_wall_seconds": measured_wall,
            "capacity_is_private_worst_case_bound": False,
            "self_cpu_seconds": time.process_time() - started_cpu,
            "wall_seconds": time.monotonic() - started_wall,
            "private_inputs": 0, "numpy_calls": 0,
        }), flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
