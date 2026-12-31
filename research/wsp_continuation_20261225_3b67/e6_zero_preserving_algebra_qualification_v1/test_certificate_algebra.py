"""Nine frozen synthetic categories. Imported only by the reviewed qualifier."""

import copy
from fractions import Fraction as F
import struct
import unittest


ALG = None
SPEC = None
CALLS = []
RECEIPTS = frozenset({
    "check_zero_record_pair", "pair_ball_obstruction",
    "nonnegative_combination_contradiction", "anchored_continuation_score",
    "first_divergence_bounds",
})


def call(name, *args):
    entry = {"function": name, "outcome": "entered"}
    CALLS.append(entry)
    if len(CALLS) > 100:
        raise AssertionError("declared public algebra call cap exceeded")
    try:
        value = getattr(ALG, name)(*args)
        if name in RECEIPTS:
            if type(value) is not dict or "decision" not in value or value["decision"] is not None:
                raise AssertionError("algebra receipt granted a decision")
        entry.update(outcome="returned", status=value.get("status") if type(value) is dict else None)
        return value
    except BaseException as exc:
        entry.update(outcome="raised", error_type=type(exc).__name__, error=str(exc))
        raise


def vector(first=0, last=0):
    result = [F()] * 147
    result[0], result[-1] = F(first), F(last)
    return tuple(result)


def row(coefficients, gap, strict=False):
    a, b = (2, 1) if strict else (1, 2)
    return ALG.Halfspace(coefficients, F(gap), strict, a, b)


class CertificateAlgebraTests(unittest.TestCase):
    def base_record(self):
        return copy.deepcopy(SPEC["synthetic_zero_record"])

    def rejects(self, code, function, *args):
        with self.assertRaises(ALG.ContractError) as cm:
            call(function, *args)
        self.assertEqual(str(cm.exception), code)

    def test_01_lowest_index_tie(self):
        mask = [False, True, True, False, False, False]
        zeros = (F(),) * 6
        self.assertEqual(call("first_argmax", zeros, mask), 1)
        scores = bytes(48)
        hidden = struct.pack("<49d", *([0.] * 48 + [1.]))
        higher = call("ideal_policy_halfspaces", scores, hidden, mask, 2)
        lower = call("ideal_policy_halfspaces", scores, hidden, mask, 1)
        self.assertEqual(len(higher), 1)
        self.assertEqual(len(lower), 1)
        expected = [F()] * 147
        expected[48], expected[97] = F(-1), F(1)
        self.assertEqual(higher[0].coefficients, tuple(expected))
        self.assertEqual(lower[0].coefficients, tuple(-x for x in expected))
        self.assertIs(higher[0].strict, True)
        self.assertIs(lower[0].strict, False)
        self.assertEqual((higher[0].gap, lower[0].gap), (F(), F()))
        self.rejects("DESIRED_LEGAL_ACTION", "ideal_policy_halfspaces", scores, hidden, mask, 0)

    def test_02_signed_zero_record(self):
        parent = self.base_record()
        before = copy.deepcopy(parent)
        result = call("check_zero_record_pair", parent, copy.deepcopy(parent))
        self.assertEqual(result["status"], "recorded_fields_identical")
        self.assertIs(result["actual_forward_origin_verified"], False)
        changed = copy.deepcopy(parent)
        changed["scores_f64le_hex"] = SPEC["signed_zero_first_word"] + "00" * 40
        _, values = call("score_record", changed)
        self.assertEqual(values[0], F())
        self.rejects("ZERO_RECORD_NOT_IDENTICAL", "check_zero_record_pair", parent, changed)
        self.assertEqual(parent, before)

    def test_03_malformed_schema(self):
        mutants = []
        def add(name, code, edit):
            record = self.base_record()
            edit(record)
            mutants.append((name, code, record))
        add("bool_action", "ACTION_TYPE_RANGE", lambda r: r.update(action=True))
        add("integer_mask", "LEGAL_MASK", lambda r: r["legal"].__setitem__(0, 1))
        add("tuple_mask", "LEGAL_MASK", lambda r: r.update(legal=tuple(r["legal"])))
        add("empty_legal", "LEGAL_MASK", lambda r: r.update(legal=[False]*6))
        add("extra_record_key", "SCORE_RECORD_KEYS", lambda r: r.update(unexpected=None))
        add("extra_binding", "DIGEST_KEY_SET", lambda r: r["binding"].update(extra="0"*64))
        add("missing_auxiliary", "DIGEST_KEY_SET", lambda r: r["auxiliary"].pop("hidden48_sha256"))
        add("uppercase_digest", "SHA256_WORD", lambda r: r["binding"].update(state_sha256="A"*64))
        add("score_short", "SCORE_HEX", lambda r: r.update(scores_f64le_hex="0"*94))
        add("score_uppercase", "SCORE_HEX", lambda r: r.update(scores_f64le_hex="A"*96))
        add("nan_score", "FINITE_F64", lambda r: r.update(scores_f64le_hex=SPEC["nan_first_word"]+"00"*40))
        add("infinite_score", "FINITE_F64", lambda r: r.update(scores_f64le_hex=SPEC["infinite_first_word"]+"00"*40))
        add("wrong_recorded_argmax", "RECORDED_ARGMAX", lambda r: r.update(action=1))
        add("boolean_digest", "SHA256_WORD", lambda r: r["binding"].update(state_sha256=True))
        self.assertEqual([x[0] for x in mutants], SPEC["malformed_record_cases"])
        for name, code, record in mutants:
            with self.subTest(name=name):
                self.rejects(code, "score_record", record)
        self.rejects("F64_EXTENT", "words", bytearray(48), 6)
        self.rejects("F64_EXTENT", "words", bytes(47), 6)
        self.rejects("EXACT_RATIONAL_TYPE", "first_argmax", (True,)+(F(),)*5, [True]*6)
        self.rejects("F64_EXTENT", "ideal_policy_halfspaces", bytes(48), bytes(384), [True]*6, 0)
        self.rejects("BIAS_COORDINATE_ONE", "ideal_policy_halfspaces", bytes(48), bytes(392), [True]*6, 0)
        self.rejects("DESIRED_LEGAL_ACTION", "ideal_policy_halfspaces", bytes(48),
                     struct.pack("<49d", *([0.]*48+[1.])), [True]*6, False)
        self.rejects("EXACT_RATIONAL_TYPE", "pair_ball_obstruction", row(vector(1), -1), False)
        self.rejects("EXACT_RATIONAL_EXTENT", "pair_ball_obstruction", row(vector(1), -1), 1 << 16385)

    def test_04_sphere_tangent(self):
        for item in SPEC["sphere_cases"]:
            with self.subTest(case=item["id"]):
                result = call("pair_ball_obstruction", row(vector(1), -1, item["strict"]), F(item["radius"]))
                self.assertEqual(result["status"], item["status"])
                self.assertEqual(result["coefficient_norm_squared"], 1)
                self.assertEqual(result["maximum_linear_response_squared"], F(item["response_squared"]))
                self.assertIs(result["machine_arithmetic_certified"], False)
                self.assertIs(result["joint_feasibility_claim"], False)

    def test_05_fixed_terminal(self):
        for item in SPEC["fixed_response_cases"]:
            with self.subTest(case=item["id"]):
                result = call("pair_ball_obstruction", row(vector(), F(item["gap"]), item["strict"]), F(1))
                self.assertEqual(result["status"], item["status"])
                self.assertEqual(result["coefficient_norm_squared"], 0)
                self.assertIs(result["machine_arithmetic_certified"], False)
                self.assertIs(result["joint_feasibility_claim"], False)

    def test_06_strict_combination(self):
        plus, minus = row(vector(1), 0, True), row(vector(-1), 0)
        result = call("nonnegative_combination_contradiction", (plus, minus), (F(1), F(1)))
        self.assertEqual(result["status"], "ideal_linear_contradiction")
        self.assertEqual(result["summed_coefficients"], vector())
        self.assertEqual(result["summed_gap"], 0)
        self.assertIs(result["positive_weight_on_strict_row"], True)
        self.assertIs(result["machine_arithmetic_certified"], False)
        negative = call("nonnegative_combination_contradiction", (row(vector(1), -1), minus), (F(1), F(1)))
        self.assertEqual(negative["status"], "ideal_linear_contradiction")
        self.assertEqual(negative["summed_gap"], -1)
        tiny = F(1, 2**80)
        residual = call("nonnegative_combination_contradiction", (plus, row(vector(-1, tiny), 0)), (F(1), F(1)))
        self.assertEqual(residual["status"], "no_certificate")
        self.assertEqual(residual["summed_coefficients"][-1], tiny)
        self.rejects("NONNEGATIVE_MULTIPLIERS", "nonnegative_combination_contradiction", (plus, minus), (F(-1), F(1)))
        self.rejects("WITNESS_EXTENT", "nonnegative_combination_contradiction", (plus,)*65, (F(1),)*65)
        self.rejects("WITNESS_EXTENT", "nonnegative_combination_contradiction", (plus, minus), (F(1),))

    def test_07_no_certificate(self):
        plus, minus = row(vector(1), 0, True), row(vector(-1), 0)
        for weights in ((F(), F()), (F(1), F())):
            result = call("nonnegative_combination_contradiction", (plus, minus), weights)
            self.assertEqual(result["status"], "no_certificate")
            self.assertIs(result["feasibility_claim_when_no_certificate"], False)
            self.assertIs(result["machine_arithmetic_certified"], False)
        short = ALG.Halfspace(vector()[:-1], F(), False, 1, 2)
        bad_type = ALG.Halfspace(vector(), F(), 1, 2, 1)
        bad_tie = ALG.Halfspace(vector(), F(), False, 2, 1)
        self.rejects("HALFSPACE_SHAPE", "pair_ball_obstruction", short, F(1))
        self.rejects("STRICT_TYPE", "pair_ball_obstruction", bad_type, F(1))
        self.rejects("PAIR_TIE_RELATION", "pair_ball_obstruction", bad_tie, F(1))

    def test_08_anchor_call_scope(self):
        item = SPEC["anchor_case"]
        args = tuple(F(item[k]) for k in ("terminal_word", "terminal_utility", "expected_child_value", "scale"))
        result = call("anchored_continuation_score", *args)
        self.assertEqual(result["score"], F(item["expected_score"]))
        self.assertIs(result["baseline_or_bellman_values_verified"], False)
        unchanged = call("anchored_continuation_score", F(1), F(1), F(1), F(1))
        self.assertEqual(unchanged["score"], 1)
        for scale in (F(), F(-1)):
            self.rejects("POSITIVE_SCORE_SCALE", "anchored_continuation_score", F(), F(), F(), scale)
        self.rejects("EXACT_RATIONAL_TYPE", "anchored_continuation_score", F(), F(), F(), True)

    def test_09_first_divergence_endpoints(self):
        fields = {
            "mean": "absolute_mean_difference_upper", "calls": "absolute_calls_difference_upper",
            "CVaR": "absolute_CVaR95_difference_upper", "NDU": "absolute_NDU_difference_upper",
        }
        for item in SPEC["divergence_cases"]:
            result = call("first_divergence_bounds", F(item["probability"]))
            self.assertEqual(result["status"], "conditional_impact_bound")
            for expected, actual in fields.items():
                self.assertEqual(result[actual], F(item[expected]))
            self.assertIs(result["coupling_and_support_verified"], False)
            self.assertIs(result["improvement_direction_claim"], False)
        for value in (F(-1,100), F(101,100)):
            self.rejects("PROBABILITY_UPPER_DOMAIN", "first_divergence_bounds", value)
        for value in (True, .01):
            self.rejects("EXACT_RATIONAL_TYPE", "first_divergence_bounds", value)
