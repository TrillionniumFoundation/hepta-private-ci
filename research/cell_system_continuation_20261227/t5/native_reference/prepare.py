"""Freeze exact signed-Q32 cases; no floating arithmetic or native execution."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import random

S, MIN, MAX, U64 = 1 << 32, -(1 << 63), (1 << 63) - 1, (1 << 64) - 1
SEED = 20261226


class ArithmeticTrap(Exception):
    """The primitive's observable arithmetic failure class."""


def q32_mul(a, b):
    if any(type(x) is not int or not MIN <= x <= MAX for x in (a, b)):
        raise ValueError("exact signed-i64 inputs required")
    product = a * b
    magnitude = abs(product) // S
    answer = -magnitude if product < 0 else magnitude
    if not MIN <= answer <= MAX:
        raise ArithmeticTrap("overflow")
    return answer


def limb_mul(a, b):
    """Independent bounded-u64 transcription to check the limb construction."""
    a_bits, b_bits = a % (1 << 64), b % (1 << 64)
    aa = (-a_bits) % (1 << 64) if a < 0 else a_bits
    bb = (-b_bits) % (1 << 64) if b < 0 else b_bits
    a1, a0 = divmod(aa, S)
    b1, b0 = divmod(bb, S)
    p00, p01, p10, p11 = a0 * b0, a0 * b1, a1 * b0, a1 * b1
    low_sum = p01 % S + p10 % S + p00 // S
    high = p11 + p01 // S + p10 // S + low_sum // S
    assert all(0 <= x <= U64 for x in (p00, p01, p10, p11, low_sum, high))
    negative = (a < 0) != (b < 0)
    limit = -MIN if negative else MAX
    if high > limit // S:
        raise ArithmeticTrap("overflow")
    magnitude = high * S + low_sum % S
    assert magnitude <= U64
    if magnitude > limit:
        raise ArithmeticTrap("overflow")
    return -magnitude if negative else magnitude


def plasticity_delta(e, m, eta, scale, lo, hi, multiply=q32_mul):
    if any(type(x) is not int or not MIN <= x <= MAX
           for x in (e, m, eta, scale, lo, hi)):
        raise ValueError("six exact signed-i64 inputs required")
    delta = multiply(multiply(multiply(e, m), eta), scale)
    if lo > hi:
        raise ArithmeticTrap("bounds")
    return min(max(delta, lo), hi)


def outcome(function, arguments):
    try:
        return {"status": "returned", "values": [function(*arguments)]}, None
    except ArithmeticTrap as error:
        return {"status": "trapped"}, str(error)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases, labels, trap_codes = [], [], []

    def add(function, arguments, label):
        oracle = q32_mul if function == "q32_mul" else plasticity_delta
        bounded = limb_mul if function == "q32_mul" else (
            lambda *values: plasticity_delta(*values, multiply=limb_mul))
        expected, code = outcome(oracle, arguments)
        if (expected, code) != outcome(bounded, arguments):
            raise AssertionError("integer oracle and limb transcription disagree")
        cases.append(dict(function=function, arguments=list(arguments), expected=expected))
        labels.append(label)
        trap_codes.append(code)

    grid = (MIN, MIN + 1, -S - 1, -S, -S + 1, -S // 2, -1,
            0, 1, S // 2, S - 1, S, S + 1, MAX - 1, MAX)
    for values in itertools.product(grid, repeat=2):
        add("q32_mul", values, "signed_endpoint_grid")
    for a, b in ((MIN // 2 - 1, 2 * S), (MIN // 2, 2 * S),
                 (MIN // 2 + 1, 2 * S), (MAX // 2 - 1, 2 * S),
                 (MAX // 2, 2 * S), (MAX // 2 + 1, 2 * S),
                 (MIN + 1, S + 1), (MAX, -S - 1)):
        add("q32_mul", (a, b), "signed_limit_adjacent")
    rng = random.Random(SEED)
    for index in range(96):
        low, high = (MIN, MAX) if index % 2 else (-4 * S, 4 * S)
        add("q32_mul", (rng.randint(low, high), rng.randint(low, high)),
            "fixed_random_full_or_q32_local")

    directed = [
        ((S, S, S, S, MIN, MAX), "identity"),
        ((0, MAX, MAX, MAX, MIN, MAX), "zero_eligibility"),
        ((MAX, 0, MAX, MAX, MIN, MAX), "zero_modulator"),
        ((MAX, S, 0, MAX, MIN, MAX), "zero_learning_rate"),
        ((MAX, S, S, 0, MIN, MAX), "zero_scale"),
        ((S, S, S, S, 2 * S, 3 * S), "lower_clamp"),
        ((-S, S, S, S, -S // 2, 0), "upper_clamp"),
        ((S, S, S, S, S, S), "singleton_bounds"),
        ((0, S, S, S, 1, -1), "inverted_bounds"),
        ((MIN, S, S, S, MIN, MAX), "minimum_preserved"),
        ((MAX, S, S, S, MIN, MAX), "maximum_preserved"),
        ((MAX, MAX, S, 0, MIN, MAX), "stage_one_overflow_before_zero"),
        ((MAX, S, 2 * S, 0, MIN, MAX), "stage_two_overflow_before_zero"),
        ((MAX, S, S, 2 * S, MIN, MAX), "stage_three_overflow"),
        ((MAX, MAX, 0, 0, 1, -1), "overflow_precedes_bounds"),
        ((-1, 1, MAX, MAX, MIN, MAX), "negative_subquantum_stays_zero"),
        ((S, S, -S, S, MIN, MAX), "negative_learning_rate"),
        ((S, S, S, -S, MIN, MAX), "negative_scale"),
        ((MIN, -S, 0, 0, MIN, MAX), "positive_minimum_magnitude_overflow"),
        ((0, S, S, S, MIN, MIN), "minimum_singleton_clamp"),
    ]
    for values, label in directed:
        add("plasticity_delta", values, label)

    witnesses = []
    for sign in (-1, 1):
        values = (sign * (S + 1), S // 2, 2 * S, S, MIN, MAX)
        sequential = plasticity_delta(*values)
        fused_product = values[0] * values[1] * values[2] * values[3]
        fused = sign * (abs(fused_product) // (S ** 3))
        reordered = q32_mul(q32_mul(q32_mul(values[0], values[2]), values[1]), values[3])
        assert sequential != fused and sequential != reordered
        witnesses.append(dict(arguments=list(values), sequential=sequential,
                              fused=fused, eta_before_modulator=reordered))
        add("plasticity_delta", values, "sequential_rounding_counterexample")

    for signs in itertools.product((-1, 1), repeat=4):
        values = tuple(sign * (S + 1) for sign in signs) + (MIN, MAX)
        add("plasticity_delta", values, "all_factor_signs")
    for index in range(96):
        low, high = (MIN, MAX) if index % 4 == 0 else (-4 * S, 4 * S)
        factors = tuple(rng.randint(low, high) for _ in range(4))
        bounds = (-2 * S, 2 * S) if index % 7 else (1, -1)
        add("plasticity_delta", factors + bounds, "fixed_random_delta_and_bounds")
    assert len(cases) <= 512
    source = Path(__file__).resolve().parent
    workload = dict(schema="hepta.hia.agent.workload.v1", cases=cases,
                    warmup_iterations=0, repetitions=1)
    protocol = dict(
        schema="hepta.cells.q32.plasticity-qualification.v1", scale=S,
        arithmetic_profile="fixed-q32-toward-zero-v1", random_seed=SEED,
        source_revision="26eb2d635916be55600fdd1c47cc4d07d24e2805",
        source_sha256=hashlib.sha256((source / "kernel.hiaasm").read_bytes()).hexdigest(),
        prepare_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        workload_cases=len(cases), workload_labels=labels, expected_trap_codes=trap_codes,
        function_counts=dict(Counter(case["function"] for case in cases)),
        status_counts=dict(Counter(case["expected"]["status"] for case in cases)),
        trap_counts=dict(Counter(code for code in trap_codes if code)),
        sequential_rounding_witnesses=witnesses,
        oracle="arbitrary-precision signed product, magnitude quotient, explicit i64 guard",
        limb_transcription_checked=True, native_code_executed=False,
        native_refinement_proved=False, finite_cases_prove_all_inputs=False,
        production_integrated=False, training=False, adoption=False,
        scope="scalar arithmetic only; excludes profile validation, candidates, learning and RSI")
    docs = {"WORKLOAD.json": workload, "PROTOCOL.json": protocol}
    args.out.mkdir(parents=True, exist_ok=False)
    receipts = {}
    for name, document in docs.items():
        data = (json.dumps(document, sort_keys=True, separators=(",", ":"),
                           allow_nan=False) + "\n").encode()
        (args.out / name).write_bytes(data)
        receipts[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    print(json.dumps(dict(files=receipts, cases=len(cases),
                         statuses=protocol["status_counts"]), sort_keys=True))


if __name__ == "__main__":
    main()
