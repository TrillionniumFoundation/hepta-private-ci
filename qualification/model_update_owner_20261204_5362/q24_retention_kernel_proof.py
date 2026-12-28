"""Exact arithmetic witnesses and a model interpreter of one retained HIA IR.

This is neither native HIA execution nor a benchmark of Cell training. It uses
Python integers/Fraction, records source identities, and deliberately reports
the difference between a row arithmetic primitive and the complete Cell API.
"""

from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import itertools
import json
import random
import time

Q = 1 << 24
B = 8 * Q
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
RETAINED_SHA = "63c158690f57842b5a0474961ba0f03a73ea0fee00903a24899e6a1de4774c80"


def trunc_div(a, b):
    assert b > 0
    return (abs(a) // b) * (-1 if a < 0 else 1)


def nearest_ties_away(value):
    """Exact analogue of f64::round on an exactly represented rational."""
    magnitude = (2 * abs(value.numerator) + value.denominator) // (2 * value.denominator)
    return -magnitude if value < 0 else magnitude


def checked64(x):
    if not I64_MIN <= x <= I64_MAX:
        raise OverflowError(x)
    return x


def raw_row(xs, ws, bias):
    return trunc_div(sum(x * w for x, w in zip(xs, ws, strict=True)) + bias * Q, Q)


def quotient_residue_row(xs, ws, bias):
    qsum, rsum = bias, 0
    for x, w in zip(xs, ws, strict=True):
        product = checked64(x * w)
        qsum = checked64(qsum + (product >> 24))
        rsum = checked64(rsum + (product & (Q - 1)))
    floor = checked64(qsum + (rsum >> 24))
    return floor + int(floor < 0 and (rsum & (Q - 1)) != 0)


class HiaTrap(Exception):
    pass


class ModelInterpreter:
    """Models the explicit scalar instructions used by the pinned retained IR."""

    def __init__(self, program):
        self.functions = {f["name"]: f for f in program["functions"]}

    def call(self, name, arguments):
        f = self.functions[name]
        assert len(arguments) == len(f["params"])
        blocks = {b["id"]: b for b in f["blocks"]}
        block = blocks[f["entry"]]
        values = arguments
        for _ in range(8):
            assert len(block["params"]) == len(values)
            env = {p["name"]: v for p, v in zip(block["params"], values, strict=True)}
            for op in block["ops"]:
                a = [env[x] for x in op["args"]]
                kind = op["op"]
                if kind == "const":
                    value = op["attrs"]["value"]
                elif kind == "call":
                    value = self.call(op["attrs"]["function"], a)
                elif kind == "compare.ge":
                    value = a[0] >= a[1]
                elif kind == "compare.le":
                    value = a[0] <= a[1]
                elif kind == "compare.lt":
                    value = a[0] < a[1]
                elif kind == "compare.ne":
                    value = a[0] != a[1]
                elif kind == "bool.and":
                    assert all(type(x) is bool for x in a)
                    value = a[0] and a[1]
                elif kind == "int.mul.checked":
                    value = checked64(a[0] * a[1])
                elif kind == "int.add.checked":
                    value = checked64(a[0] + a[1])
                elif kind == "int.shr.checked":
                    assert 0 <= a[1] < 64
                    value = checked64(a[0]) >> a[1]
                elif kind == "bit.and":
                    value = checked64(a[0]) & checked64(a[1])
                elif kind == "select":
                    assert type(a[0]) is bool
                    value = a[1] if a[0] else a[2]
                else:
                    raise AssertionError("Unmodeled instruction: " + kind)
                assert len(op["out"]) == 1
                env[op["out"][0]["name"]] = value
            term = block["term"]
            if term["op"] == "ret":
                assert len(term["values"]) == 1
                return env[term["values"][0]]
            if term["op"] == "trap":
                raise HiaTrap(term["code"])
            assert term["op"] == "branch"
            destination = term["then"] if env[term["cond"]] else term["else"]
            values = [env[a] for a in destination["args"]]
            block = blocks[destination["target"]]
        raise AssertionError("Unexpected loop in retained scalar candidate")


def output_interval(k):
    if k > 0:
        return k * Q, (k + 1) * Q - 1
    if k < 0:
        return (k - 1) * Q + 1, k * Q
    return -Q + 1, Q - 1


def run(candidate):
    raw = candidate.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == RETAINED_SHA
    program = json.loads(raw)
    ir = ModelInterpreter(program)
    f64 = ir.functions["row64"]
    compute = next(b for b in f64["blocks"] if b["id"] == "compute")
    constants = {o["out"][0]["name"]: o["attrs"]["value"]
                 for o in compute["ops"] if o["op"] == "const"}
    products = [o for o in compute["ops"] if o["op"] == "int.mul.checked"]
    weights = [constants[o["args"][1]] for o in products]
    assert len(weights) == 64 and len(f64["params"]) == 65

    small = [-B, -Q, -1, 0, 1, Q, B]
    row2_cases = 0
    # A Cartesian boundary cross-section; this is not all 65-bit inputs.
    for x0, w0, x1, w1 in itertools.product(small, repeat=4):
        bias = small[(row2_cases * 3) % len(small)]
        expected = raw_row([x0, x1], [w0, w1], bias)
        assert ir.call("row2", [x0, w0, x1, w1, bias]) == expected
        row2_cases += 1
    rng = random.Random(536220261204)
    row64_cases = 0
    vectors = [[0] * 64, [B] * 64, [-B] * 64,
               [B if w >= 0 else -B for w in weights]]
    vectors += [[rng.randint(-B, B) for _ in range(64)] for _ in range(256)]
    for xs in vectors:
        bias = rng.choice(small)
        assert ir.call("row64", [*xs, bias]) == raw_row(xs, weights, bias)
        row64_cases += 1
    rejected = 0
    for name, args, positions in [("row2", [0] * 5, range(5)),
                                   ("row64", [0] * 65, [0, 31, 63, 64])]:
        for position in positions:
            for invalid in (-B - 1, B + 1):
                data = list(args)
                data[position] = invalid
                try:
                    ir.call(name, data)
                except HiaTrap:
                    rejected += 1
                else:
                    raise AssertionError("Missing operand range rejection")

    for n in (1, 2, 64, 511, 512, 4096):
        for sign in (-1, 1):
            xs, ws, bias = [sign * B] * n, [B] * n, sign * B
            assert quotient_residue_row(xs, ws, bias) == raw_row(xs, ws, bias)
        xs = [rng.randint(-B, B) for _ in range(n)]
        ws = [rng.randint(-B, B) for _ in range(n)]
        assert quotient_residue_row(xs, ws, 1) == raw_row(xs, ws, 1)

    for k in range(-8, 9):
        low, high = output_interval(k)
        assert trunc_div(low, Q) == k == trunc_div(high, Q)
        assert trunc_div(low - 1, Q) != k and trunc_div(high + 1, Q) != k

    # One exact lattice-preserving candidate from the prior strict-retention example.
    parent = [(-3 * Q // 4, 3 * Q // 4), (3 * Q // 4, Q // 4)]
    candidate_rows = [(0, 3 * Q // 4), (0, Q // 4)]
    train = [(-Q // 2, (0, Q))] * 3 + [(Q // 2, (Q, 0))] * 3
    def loss(rows, data):
        return sum((F(raw_row([x], [w], b) - y[j], Q)) ** 2
                   for x, y in data for j, (w, b) in enumerate(rows))
    retention_a = [(0, (Q, 0))]
    retention_b = [(Q, (Q, 0))]
    assert loss(parent, retention_a) == loss(candidate_rows, retention_a) == F(1, 8)
    assert loss(parent, retention_b) == 2 and loss(candidate_rows, retention_b) == F(1, 8)
    assert loss(parent, train) == F(159, 16) and loss(candidate_rows, train) == F(15, 4)
    penalty = 2 * sum(F(cw - pw, Q) ** 2 + F(cb - pb, Q) ** 2
                      for (cw, cb), (pw, pb) in zip(candidate_rows, parent, strict=True))
    assert loss(candidate_rows, train) + penalty == 6
    for (cw, cb), (pw, pb) in zip(candidate_rows, parent, strict=True):
        assert (cw - pw) * 0 + (cb - pb) * Q == 0

    # Exact fixed-prior scalar ridge; rounding after each update changes the result.
    w0, p0, y1, y2 = F(0), F(1), F(3, Q), F(0)
    w1 = w0 + (y1 - w0) * p0 / (1 + p0)
    p1 = p0 / (1 + p0)
    exact_w2 = w1 + (y2 - w1) * p1 / (1 + p1)
    rounded_w1 = F(trunc_div((w1 * Q).numerator, (w1 * Q).denominator), Q)
    rounded_w2 = rounded_w1 + (y2 - rounded_w1) * p1 / (1 + p1)
    pooled_q = trunc_div((exact_w2 * Q).numerator, (exact_w2 * Q).denominator)
    sequential_q = trunc_div((rounded_w2 * Q).numerator, (rounded_w2 * Q).denominator)
    assert pooled_q == 1 and sequential_q == 0

    # Current Cell coefficient freezing uses nearest/ties-away, distinct from
    # inference's final truncating division. This second witness matches that
    # policy; it does not assert that production currently implements RLS.
    nearest_y1 = F(1, Q)
    nearest_w1 = nearest_y1 / 2
    nearest_w1_q = nearest_ties_away(nearest_w1 * Q)
    nearest_state = F(nearest_w1_q, Q)
    nearest_w2 = nearest_state + (F(0) - nearest_state) * p1 / (1 + p1)
    nearest_sequential_q = nearest_ties_away(nearest_w2 * Q)
    nearest_pooled_q = nearest_ties_away(nearest_y1 * Q / 3)
    assert (nearest_w1_q, nearest_sequential_q, nearest_pooled_q) == (1, 1, 0)

    row2_out = ir.call("row2", [B, B, B, B, B])
    row64_out = ir.call("row64", [*[B if w >= 0 else -B for w in weights], B])
    assert row2_out == 136 * Q and row2_out > B and row64_out > B
    return {
        "kind": "exact_arithmetic_and_retained_IR_model_witness",
        "native_HIA_execution": False, "native_Rust_execution": False,
        "training_or_performance_benchmark": False,
        "candidate_sha256": RETAINED_SHA,
        "modeled_checked_arithmetic": "signed i64; arithmetic right shift; positive-mask AND",
        "row2_boundary_cross_section_cases": row2_cases,
        "row64_fixed_weight_cases": row64_cases,
        "operand_bounds_traps": rejected,
        "row64_parameters": len(f64["params"]),
        "row64_fixed_weights_q24": weights,
        "row64_sum_abs_weights_q24": sum(map(abs, weights)),
        "primitive_out_of_Cell_range": {"row2_q24": row2_out, "row64_q24": row64_out,
                                         "Cell_limit_q24": B},
        "quotient_residue_proved_domain": {"width_at_most": 4096, "operand_bound": B,
            "product_abs_bound": B * B,
            "quotient_sum_abs_bound_before_carry": B + 4096 * (B * B // Q),
            "residue_sum_upper_bound": 4096 * (Q - 1)},
        "i64_single_accumulator_worst_case": {"max_safe_width_including_bias": 511,
            "width_511_sum": 511 * B * B + B * Q,
            "width_512_sum": 512 * B * B + B * Q, "i64_max": I64_MAX},
        "exact_retention_lattice_candidate": {
            "parent_train_SSE": "159/16", "candidate_train_SSE": "15/4",
            "candidate_ridge_objective": "6", "retention_A_before_and_after": "1/8",
            "retention_B_before": "2", "retention_B_after": "1/8",
            "declared_anchor": "x_q24=0, augmented bias=Q", "outputs_preserved_by_integer_zero_dot": True},
        "sequential_rounding_counterexample": {"lambda": "1", "z1": "1", "z2": "1",
            "state_freezer": "truncation toward zero; not the current ridge coefficient freezer",
            "y1_q24": 3, "y2_q24": 0, "prior_q24": 0,
            "exact_pooled_then_quantized_q24": pooled_q,
            "quantized_after_each_update_q24": sequential_q},
        "current_freezer_policy_counterexample": {"lambda": "1", "z1": "1", "z2": "1",
            "state_freezer": "nearest; halfway values away from zero, matching coefficient f64::round",
            "y1_q24": 1, "y2_q24": 0, "prior_q24": 0,
            "first_quantized_q24": nearest_w1_q,
            "exact_pooled_then_quantized_q24": nearest_pooled_q,
            "quantized_after_each_update_q24": nearest_sequential_q,
            "production_RLS_is_implemented_or_buggy_claim": False},
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("candidate", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    result = run(args.candidate)
    result["python_witness_wall_seconds"] = time.monotonic() - wall
    result["python_witness_cpu_seconds"] = time.process_time() - cpu
    result["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "row64_fixed_weights_q24"}, sort_keys=True))
