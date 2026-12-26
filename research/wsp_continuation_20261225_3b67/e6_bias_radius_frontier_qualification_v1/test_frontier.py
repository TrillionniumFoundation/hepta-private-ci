"""Small independent hand menu; no actual curve, data, model or execution on import."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import io
import unittest

import frontier
from rn64_reference import ContractError, RNOverflow

SIGN = 1 << 63
ONE = 0x3ff0000000000000
MAXIMUM = 0x4020000000000000
MAX_FINITE = 0x7fefffffffffffff
LOW = (1023 - 55) << 52
HALF = (1023 - 54) << 52
API = Counter()
WORK = Counter()


def call(function, *args, refusal=None):
    API["requests"] += 1
    try:
        out = function(*args)
    except BaseException as error:
        if refusal is None or type(error) is not refusal:
            raise
        API["expected_refusals"] += 1
        API["overflow_refusals" if refusal is RNOverflow else "contract_refusals"] += 1
        return None
    if refusal is not None:
        raise AssertionError("EXPECTED_REFUSAL")
    API["returns"] += 1
    return out


def cell(left, right, mean=F()):
    return {"word_start": left, "word_end_exclusive": right, "mean": mean,
            "risk": -mean, "calls": F(1), "J": 5 * mean / 4 - F(1, 100), "atoms": 1}


class Tiny(unittest.TestCase):
    def test_zero_words_preserved_at_zero(self):
        old = (SIGN, 0, ONE)
        new, square = call(frontier.distance_at, old, 0, WORK)
        self.assertEqual(new, old)
        self.assertEqual(square, 0)

    def test_midpoint_plateau_and_successor(self):
        old = (0, ONE, ONE)
        cases = ((LOW, F(1, 1 << 55), ONE),
                 (HALF, F(1, 1 << 54), ONE),
                 (HALF + 1, F(1, 1 << 54) + F(1, 1 << 106), ONE - 1))
        for word, exact_t, other_word in cases:
            new, square = call(frontier.distance_at, old, word, WORK)
            self.assertEqual(new, (SIGN | word, other_word, other_word))
            expected = exact_t * exact_t + (F(2, 1 << 106) if word == HALF + 1 else 0)
            self.assertEqual(square, expected)
            self.assertNotEqual(square, 3 * exact_t * exact_t)

    def test_exact_radius_equality_and_first_infeasible(self):
        curves = (cell(0, HALF), cell(HALF, HALF + 1, F(1, 2)),
                  cell(HALF + 1, MAXIMUM + 1, F(1)))
        out = call(frontier.choose, (0, ONE, ONE), 0, curves, HALF, True, WORK)
        self.assertEqual(out["selected"]["parameter_word"], HALF)
        self.assertEqual(out["selected"]["distance_squared"], F(1, 1 << 108))
        self.assertEqual(out["radius_squared"], F(1, 1 << 108))
        self.assertEqual(out["first_infeasible_left_endpoint"]["word_start"], HALF + 1)
        self.assertEqual(out["feasible_left_endpoints"], 2)
        self.assertFalse(out["candidate_authorized"])
        self.assertFalse(out["quality_or_implementation_equivalence_proved"])

    def test_zero_radius_plateau_and_smallest_tie(self):
        curves = (cell(0, LOW), cell(LOW, HALF), cell(HALF, HALF + 1),
                  cell(HALF + 1, MAXIMUM + 1, F(1)))
        out = call(frontier.choose, (ONE, ONE, ONE), 0, curves, 0, True, WORK)
        self.assertEqual(out["selected"]["parameter_word"], 0)
        self.assertEqual(out["selected"]["new_bias3_words"], (ONE, ONE, ONE))
        self.assertEqual(out["selected"]["distance_squared"], 0)
        self.assertEqual(out["feasible_left_endpoints"], 3)
        first = out["first_infeasible_left_endpoint"]
        self.assertEqual(first["cell_index"], 3)
        self.assertEqual(first["distance_squared"], F(3, 1 << 106))

    def test_subnormal_norm_and_radius(self):
        new, square = call(frontier.distance_at, (0, 0, 0), 1, WORK)
        self.assertEqual(new, (SIGN | 1,) * 3)
        self.assertEqual(square, F(3, 1 << 2148))
        curves = (cell(0, 1), cell(1, 2, F(1, 2)), cell(2, MAXIMUM + 1, F(1)))
        out = call(frontier.choose, (0, ONE, ONE), 0, curves, 1, True, WORK)
        self.assertEqual(out["selected"]["parameter_word"], 1)
        self.assertEqual(out["selected"]["distance_squared"], F(1, 1 << 2148))
        self.assertEqual(out["first_infeasible_left_endpoint"]["distance_squared"], F(1, 1 << 2146))

    def test_largest_scale_finite_endpoint(self):
        exponent = 1020
        a_word = (1023 + exponent) << 52
        maximum = (1026 + exponent) << 52
        curves = (cell(0, maximum), cell(maximum, maximum + 1, F(1)))
        out = call(frontier.choose, (a_word, 0, SIGN | a_word), exponent, curves, MAX_FINITE, True, WORK)
        expected_words = (SIGN | (2045 << 52) | (3 << 50),
                          SIGN | (2046 << 52),
                          SIGN | (2046 << 52) | (1 << 49))
        self.assertEqual(out["selected"]["parameter_word"], maximum)
        self.assertEqual(out["selected"]["new_bias3_words"], expected_words)
        self.assertEqual(out["selected"]["distance_squared"], F(192 * (1 << 2040)))
        self.assertIsNone(out["first_infeasible_left_endpoint"])

    def test_unproved_never_selects_or_calls_RN(self):
        before = dict(WORK)
        out = call(frontier.choose, (0, 0, 0), 0, (cell(0, MAXIMUM + 1),), 0, False, WORK)
        self.assertEqual(out["status"], "PROJECTED_ONLY")
        self.assertIsNone(out["selected"])
        self.assertFalse(out["candidate_authorized"])
        self.assertEqual(WORK["bias_RN_add_attempts"], before.get("bias_RN_add_attempts", 0))

    def test_full_curve_refusals_happen_before_RN(self):
        for kind in range(9):
            curves = [cell(0, HALF), cell(HALF, MAXIMUM + 1, F(1, 2))]
            if kind == 0: curves = []
            elif kind == 1: curves[0]["word_start"] = 1
            elif kind == 2: curves[1]["word_start"] = HALF + 1
            elif kind == 3: curves[1]["word_start"] = HALF - 1
            elif kind == 4: curves[-1]["word_end_exclusive"] = MAXIMUM
            elif kind == 5: curves[-1]["word_end_exclusive"] = MAXIMUM + 2
            elif kind == 6: curves[0]["mean"] = 0.0
            elif kind == 7: curves[0]["J"] = F()
            else: curves[0]["atoms"] = True
            before = WORK["bias_RN_add_attempts"]
            call(frontier.choose, (0, 0, 0), 0, tuple(curves), 0, kind != 0, WORK, refusal=ContractError)
            self.assertEqual(WORK["bias_RN_add_attempts"], before)

    def test_type_scale_and_radius_refusals(self):
        for kind in range(9):
            old, exponent, radius, proved = (0, 0, 0), 0, ONE, True
            if kind == 0: old = [0, 0, 0]
            elif kind == 1: old = (False, 0, 0)
            elif kind == 2: exponent = False
            elif kind == 3: exponent = 1021
            elif kind == 4: old = (0x4000000000000000, 0, 0)
            elif kind == 5: radius = SIGN | ONE
            elif kind == 6: radius = SIGN
            elif kind == 7: radius = 0x7ff0000000000000
            else: proved = 1
            before = WORK["bias_RN_add_attempts"]
            call(frontier.choose, old, exponent, (cell(0, MAXIMUM + 1),), radius, proved, WORK,
                 refusal=ContractError)
            self.assertEqual(WORK["bias_RN_add_attempts"], before)

    def test_distance_refusal_and_overflow_prefix(self):
        call(frontier.distance_at, (0, 0, 0), SIGN, WORK, refusal=ContractError)
        call(frontier.distance_at, (0, 0, 0), False, WORK, refusal=ContractError)
        before_attempt = WORK["bias_RN_add_attempts"]
        before_return = WORK["bias_RN_add_returns"]
        call(frontier.distance_at, (SIGN | MAX_FINITE, 0, 0), MAX_FINITE, WORK, refusal=RNOverflow)
        self.assertEqual(WORK["bias_RN_add_attempts"], before_attempt + 1)
        self.assertEqual(WORK["bias_RN_add_returns"], before_return)


def run():
    if API or WORK:
        raise RuntimeError("one fixed qualification per fresh process")
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Tiny))
    expected_api = {"requests": 31, "returns": 10, "expected_refusals": 21,
                    "contract_refusals": 20, "overflow_refusals": 1}
    expected_work = {"selection_attempts": 23, "selections_completed": 4,
                     "rank_unproved_refusals": 1, "bias_RN_add_attempts": 52,
                     "bias_RN_add_returns": 51, "exact_three_bias_distances_completed": 17}
    okay = result.wasSuccessful() and result.testsRun == 10 and dict(API) == expected_api and dict(WORK) == expected_work
    return {"schema": "hepta.e6.radius-frontier.synthetic.v1", "passed": okay,
            "methods": result.testsRun, "api": dict(API), "expected_api": expected_api,
            "work": dict(WORK), "expected_work": expected_work,
            "failures": len(result.failures), "errors": len(result.errors), "log": stream.getvalue(),
            "new_real_curves_or_TRAIN_TEST": 0, "model_calls": 0, "Core_calls": 0,
            "native_calls": 0, "new_PMFS": 0, "parameter_writes": 0, "adoption_authorized": False}

