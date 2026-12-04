"""Exact arithmetic experiment only; does not execute Rust, HIA or a model.

Compare a bounded, checked-i64 Q24 decomposition with an independent unbounded
integer dot product followed by one truncation toward zero. Preserve the
production range rejection; never use Python // for signed truncation.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import pathlib
import random
import resource
import time

Q = 1 << 24
M = 8 * Q
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
BLOCK = 511
OUT = pathlib.Path(__file__).with_name("Q24_I64_EXACT_RESULTS.json")


def tzdiv(a: int, b: int) -> int:
    assert b > 0
    return (1 if a >= 0 else -1) * (abs(a) // b)


def i64(x: int) -> int:
    if not I64_MIN <= x <= I64_MAX:
        raise OverflowError(x)
    return x


def normalize(qsum: int, rsum: int, scale: int) -> int:
    carry = tzdiv(rsum, scale)
    q = i64(qsum + carry)
    r = i64(rsum - i64(carry * scale))
    assert abs(r) < scale
    if q > 0 and r < 0:
        return i64(q - 1)
    if q < 0 and r > 0:
        return i64(q + 1)
    return q


def chunked(features: list[int], weights: list[int], bias: int) -> tuple[int, dict]:
    assert len(features) == len(weights) and 1 <= len(features) <= 4096
    assert abs(bias) <= M and all(abs(x) <= M for x in features + weights)
    qsum = rsum = 0
    largest = 0
    blocks = 0
    for start in range(0, len(features), BLOCK):
        acc = i64(bias * Q) if start == 0 else 0
        for j in range(start, min(start + BLOCK, len(features))):
            acc = i64(acc + i64(features[j] * weights[j]))
            largest = max(largest, abs(acc))
        quotient = tzdiv(acc, Q)
        remainder = i64(acc - i64(quotient * Q))
        qsum = i64(qsum + quotient)
        rsum = i64(rsum + remainder)
        blocks += 1
    result = normalize(qsum, rsum, Q)
    return result, {"blocks": blocks, "largest_partial_abs": largest,
                    "quotient_sum": qsum, "remainder_sum": rsum}


def reference(features: list[int], weights: list[int], bias: int) -> int:
    exact = bias * Q + sum(x * w for x, w in zip(features, weights, strict=True))
    return tzdiv(exact, Q)


def row_outcome(raw: int) -> dict:
    return {"ok_q24": raw} if -M <= raw <= M else {"error": "OutputRangeViolation"}


def main() -> None:
    assert not OUT.exists(), "create-only experiment output"
    wall = time.perf_counter()
    cpu = time.process_time()
    bounds = {
        "q": Q, "parameter_feature_bias_bound": M, "maximum_width": 4096,
        "i64_max": I64_MAX, "safe_single_accumulator_width": BLOCK,
        "single_511_abs_bound": (64 * 511 + 8) * Q * Q,
        "single_512_positive_bound": (64 * 512 + 8) * Q * Q,
        "whole_4096_abs_bound": (64 * 4096 + 8) * Q * Q,
        "block_count_at_4096": (4096 + BLOCK - 1) // BLOCK,
        "quotient_sum_abs_bound": (64 * 4096 + 8) * Q,
        "remainder_sum_abs_strict_bound": 9 * Q,
    }
    assert bounds["single_511_abs_bound"] <= I64_MAX
    assert bounds["single_512_positive_bound"] > I64_MAX
    assert bounds["quotient_sum_abs_bound"] + 9 < I64_MAX
    assert bounds["remainder_sum_abs_strict_bound"] < I64_MAX

    # Independently exhaust small-scale quotient/remainder normalization,
    # including positive integer plus negative fractional remainder and vice versa.
    normalization_checks = 0
    for scale in (1, 2, 3, 8, 17):
        for qsum in range(-12, 13):
            for rsum in range(-9 * scale, 9 * scale + 1):
                got = normalize(qsum, rsum, scale)
                expected = tzdiv(qsum * scale + rsum, scale)
                assert got == expected
                normalization_checks += 1

    cases = []
    evidence = []
    widths = (1, 2, 63, 64, 255, 256, 510, 511, 512, 513, 1022, 1023, 2048, 4096)
    rng = random.Random(0x3F50_20261204)
    for d in widths:
        cases.extend([
            (f"positive_bound_{d}", [M] * d, [M] * d, M),
            (f"negative_bound_{d}", [-M] * d, [M] * d, -M),
            (f"alternating_extremes_{d}", [M if j % 2 else -M for j in range(d)], [M] * d, 0),
            (f"zero_features_positive_bias_{d}", [0] * d, [M] * d, M),
            (f"zero_features_negative_bias_{d}", [0] * d, [-M] * d, -M),
            (f"seeded_mixed_sign_{d}", [rng.randrange(-M, M + 1) for _ in range(d)],
             [rng.randrange(-M, M + 1) for _ in range(d)], rng.randrange(-M, M + 1)),
        ])
    # Cancellation after a prefix whose exact value exceeds signed i64.
    cases.append(("4096_large_prefix_cancels", [M] * 4096, [M] * 2048 + [-M] * 2048, 0))
    for sign in (1, -1):
        f = [0] * 512
        w = [0] * 512
        f[0] = f[511] = 1
        w[0] = sign * Q
        w[511] = -sign
        cases.append((f"cross_block_fraction_sign_{sign}", f, w, 0))
        cases.append((f"bias_fraction_sign_{sign}", [1], [-sign], sign))

    digest = hashlib.sha256()
    for name, f, w, b in cases:
        got, detail = chunked(f, w, b)
        expected = reference(f, w, b)
        assert got == expected, (name, got, expected)
        assert row_outcome(got) == row_outcome(expected)
        entry = {"name": name, "width": len(f), "raw_q24": got,
                 "outcome": row_outcome(got), **detail}
        evidence.append(entry)
        digest.update(json.dumps({"name": name, "features": f, "weights": w, "bias": b},
                                 sort_keys=True, separators=(",", ":")).encode())

    counterexamples = {
        "arithmetic_shift_is_not_signed_truncation": {"numerator": -1, "shift_result": -1,
                                                      "required_result": tzdiv(-1, Q)},
        "truncate_each_term_loses_fractional_cancellation": {
            "numerator": Q - 1, "required": tzdiv(Q - 1, Q),
            "naive_sum_of_quotients": tzdiv(Q, Q) + tzdiv(-1, Q)},
        "4096_prefix_overflows_i64_but_final_is_valid_zero": {
            "prefix_2048": 2048 * M * M, "prefix_exceeds_i64": 2048 * M * M > I64_MAX,
            "final": 0},
    }
    result = {"schema": "hepta.q24.chunked-i64.exact-arithmetic-experiment.v1",
              "status": "PASS_EXACT_ARITHMETIC_ONLY", "bounds": bounds,
              "normalization_checks": normalization_checks, "affine_cases": len(cases),
              "input_cases_sha256": digest.hexdigest(), "cases": evidence,
              "counterexamples": counterexamples,
              "scope": {"rust_executed": False, "hia_executed": False, "model_calls": 0,
                        "gpu_jobs": 0, "native_speedup_measured": False,
                        "source_authority_or_membership_checks_replaced": False,
                        "original_hia_unknown_reissued_under_new_key": False},
              "cost": {"wall_seconds": time.perf_counter() - wall,
                       "process_cpu_seconds": time.process_time() - cpu,
                       "peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    with OUT.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "normalization_checks": normalization_checks,
                      "affine_cases": len(cases), "cost": result["cost"],
                      "output": str(OUT)}, sort_keys=True))


if __name__ == "__main__":
    main()
