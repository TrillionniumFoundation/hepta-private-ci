#!/usr/bin/env python3
"""Independent exact Fraction oracle for root's frozen native QR traces.

The seven named traces are finite implementation checks. Universal validity
comes from the separate proof and audited controlled Gram constructor.
This program performs no QR fit, native model execution or speed measurement.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
import time

Q = 1 << 24
Q48 = Q * Q
MASK64 = (1 << 64) - 1
LIMIT = F(1, 10**10)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def integer(value):
    require(isinstance(value, str) and len(value) <= 41 and re.fullmatch(r"-?[0-9]+", value),
            "expected bounded decimal integer string")
    n = int(value)
    require(-(1 << 127) <= n < 1 << 127, "integer outside i128")
    return n


def binary64(bits):
    require(isinstance(bits, str) and re.fullmatch(r"[0-9a-fA-F]{16}", bits),
            "expected 16 hex digits from f64::to_bits")
    word = int(bits, 16)
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    require(exponent != 2047, "nonfinite binary64 value")
    significand = fraction if exponent == 0 else fraction + (1 << 52)
    power = -1074 if exponent == 0 else exponent - 1075
    sign = -1 if word >> 63 else 1
    return F(sign * significand * (1 << power)) if power >= 0 else F(sign * significand, 1 << (-power))


def quantize_q24(value):
    """Exact counterpart of multiply-by-Q then round(), ties away from zero."""
    scaled = value * Q
    sign = -1 if scaled < 0 else 1
    scaled = abs(scaled)
    q, remainder = divmod(scaled.numerator, scaled.denominator)
    return sign * (q + int(2 * remainder >= scaled.denominator))


def fixture(p, n, seed=7):
    state = seed
    def next_u64():
        nonlocal state
        state = (state ^ (state << 13)) & MASK64
        state = (state ^ (state >> 7)) & MASK64
        state = (state ^ (state << 17)) & MASK64
        return state
    for i in range(n):
        if p == 4:
            x = [(i % 5 - 2) * Q // 4,
                 ((3 * i) % 7 - 3) * Q // 4,
                 ((i * i) % 11 - 5) * Q // 8, Q]
            first = int((5 * i + 1) % 7 < 3)
        else:
            x = [((next_u64() % 257) - 128) * Q // 128 for _ in range(p - 1)] + [Q]
            first = next_u64() & 1
        yield x, [first * Q, (1 - first) * Q]


def reconstruct(p, n):
    lam, k = Q // 8, 2
    gram = [0] * (p * p)
    rhs = [0] * (p * k)
    for i in range(p):
        gram[p * i + i] = lam * Q
    rhs[p - 1] = rhs[2 * p - 1] = lam * (Q // 2)
    for x, y in fixture(p, n):
        for i in range(p):
            for j in range(p):
                gram[p * i + j] += x[i] * x[j]
            for a in range(k):
                rhs[a * p + i] += x[i] * y[a]
    return lam, gram, rhs


def check(trace, p_from_name, n, digest):
    require(trace.get("schema") == "hepta.ridge-certificate.trace.v1", "wrong schema")
    p, k = trace.get("p"), trace.get("k")
    require(type(p) is int and 1 <= p <= 65 and p == p_from_name, "wrong feature dimension")
    require(type(k) is int and k == 2 and 0 <= n <= 256, "wrong output/row count")
    lam = integer(trace["lambda_q24"])
    require(0 < lam <= 8 * Q, "invalid regularization")
    gram = list(map(integer, trace["gram_q48"]))
    rhs = list(map(integer, trace["rhs_q48"]))
    require(len(gram) == p * p and len(rhs) == p * k, "wrong exact statistics shape")
    expected_lambda, expected_gram, expected_rhs = reconstruct(p, n)
    require((lam, gram, rhs) == (expected_lambda, expected_gram, expected_rhs),
            "statistics differ from independently reconstructed frozen fixture")
    weights = list(map(binary64, trace["weight_bits"]))
    nu = list(map(binary64, trace["numerator_upper_bits"]))
    dl = list(map(binary64, trace["denominator_lower_bits"]))
    ru = list(map(binary64, trace["relative_upper_bits"]))
    require(len(weights) == p * k and len(nu) == k and len(dl) == k and len(ru) == k,
            "wrong binary64 array shape")
    m = max(sum(abs(gram[p * i + j]) for j in range(p)) for i in range(p))
    l = lam * Q
    require(p * m <= 10**6 * l, "coarse exact-integer condition gate failed")
    norm_g = F(m, Q48)
    columns = []
    certified_quantized = 0
    for a in range(k):
        w, h = weights[p * a:p * (a + 1)], rhs[p * a:p * (a + 1)]
        residual = [sum((F(gram[p * i + j], Q48) * w[j] for j in range(p)), F(0))
                    - F(h[i], Q48) for i in range(p)]
        n_exact = max(map(abs, residual))
        d_exact = norm_g * max(map(abs, w)) + F(max(map(abs, h)), Q48)
        require(nu[a] >= n_exact >= 0, "reported numerator upper bound is too small")
        require(0 <= dl[a] <= d_exact, "reported denominator lower bound is too large/negative")
        if d_exact == 0:
            require(n_exact == 0 and nu[a] == 0 and dl[a] == 0 and ru[a] == 0,
                    "invalid exact-zero-column convention")
            r_exact = F(0)
        else:
            require(dl[a] > 0, "nonzero objective has nonpositive denominator lower bound")
            r_exact = n_exact / d_exact
            require(ru[a] >= nu[a] / dl[a], "reported relative upper bound is too small")
        require(r_exact <= ru[a] <= LIMIT, "exact decimal residual threshold failed")
        # Optional derived property, separate from the frozen acceptance gate:
        # ||w-w*||inf <= p/lambda * numerator_upper.
        solution_radius = F(p * Q, lam) * nu[a]
        quantized_flags = [quantize_q24(v - solution_radius) == quantize_q24(v + solution_radius)
                           for v in w]
        certified_quantized += sum(quantized_flags)
        columns.append({"a": a, "exact_residual_numerator": str(n_exact),
                        "reported_numerator_upper_exact": str(nu[a]),
                        "exact_denominator": str(d_exact),
                        "reported_denominator_lower_exact": str(dl[a]),
                        "exact_relative_residual": str(r_exact),
                        "reported_relative_upper_exact": str(ru[a]),
                        "absolute_solution_error_radius_exact": str(solution_radius),
                        "q24_solution_bins_certified": sum(quantized_flags),
                        "q24_solution_bin_elements": p,
                        "q24_bin_flags": quantized_flags,
                        "all_inequalities_exact": True})
    return {"p": p, "k": k, "n": n, "fixture_seed": 7,
            "trace_sha256": digest, "gram_and_rhs_reconstructed_exactly": True,
            "coarse_condition_upper_exact": str(F(p * m, l)),
            "residual_components_checked": p * k, "columns": columns,
            "q24_solution_bins_certified": certified_quantized,
            "q24_solution_bin_elements": p * k, "verified": True}


def check_primitives(path):
    raw = path.read_bytes()
    records = [json.loads(line, object_pairs_hook=unique_object) for line in raw.splitlines() if line]
    zero_count = 0
    underflow_cases = []
    for i, record in enumerate(records):
        require(record["op"] == "q48-mul", "unknown primitive trace")
        exact = F(integer(record["integer"]), Q48) * binary64(record["factor_bits"])
        lo, hi = binary64(record["lo_bits"]), binary64(record["hi_bits"])
        require(lo <= exact <= hi, "primitive enclosure failed at record " + str(i))
        zero_count += int(exact == 0)
        if 0 < abs(exact) < F(1, 1 << 1074):
            underflow_cases.append({"record": i, "exact_result": str(exact),
                                    "lo_bits": record["lo_bits"], "hi_bits": record["hi_bits"]})
    return {"trace_sha256": hashlib.sha256(raw).hexdigest(), "records": len(records),
            "exact_zero_records": zero_count, "nonzero_below_min_subnormal": underflow_cases,
            "all_enclosures_exactly_verified": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("traces", nargs="+", type=Path)
    parser.add_argument("--primitive", type=Path)
    parser.add_argument("--output", type=Path,
                        help="Optional new result file; an existing output is refused")
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    tick = time.monotonic_ns()
    results = []
    for path in args.traces:
        match = re.fullmatch(r"trace-p([0-9]+)-n([0-9]+)\.json", path.name)
        require(match is not None, "fixture origin must be an explicit trace-pP-nN.json name")
        raw = path.read_bytes()
        require(len(raw) <= 2 * 1024 * 1024, "trace too large")
        trace = json.loads(raw, object_pairs_hook=unique_object)
        results.append(check(trace, int(match[1]), int(match[2]), hashlib.sha256(raw).hexdigest()))
    report = {"schema": "hepta.ridge-certificate.fraction-oracle.v1",
                      "oracle_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "started_utc": started, "python": sys.version, "platform": platform.platform(),
                      "trace_count": len(results), "results": results,
                      "residual_components_checked": sum(x["residual_components_checked"] for x in results),
                      "q24_solution_bins_certified": sum(x["q24_solution_bins_certified"] for x in results),
                      "q24_solution_bin_elements": sum(x["q24_solution_bin_elements"] for x in results),
                      "verified": True, "universal_proof_by_finite_checks_claimed": False,
                      "fits": 0, "model_forward_calls": 0, "task_quality_evaluated": False}
    if args.primitive is not None:
        report["primitive_checks"] = check_primitives(args.primitive)
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    report["elapsed_ns"] = time.monotonic_ns() - tick
    output = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        with args.output.open("x") as handle:
            handle.write(output)
    print(output, end="")


if __name__ == "__main__":
    main()
