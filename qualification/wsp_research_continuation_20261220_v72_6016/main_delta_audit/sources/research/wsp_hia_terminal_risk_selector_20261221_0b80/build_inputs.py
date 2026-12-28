"""Freeze a terminal risk selector and independent exact-utility workload.

No Actor, learned model, DP, native program or cloud computation is run here.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import itertools
import json
import math
import struct

from core_builder import Core

ROOT = Path(__file__).resolve().parent
NAME = "wsp_f64_terminal_risk_v1"
INVALID = 0x80000000


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def program():
    b = Core(NAME, ["p_lo", "p_hi", "lower_lo", "lower_hi", "upper_lo", "upper_hi"])
    zero, sign = b.constant(0), b.constant(1 << 31)

    def normalized_high(low, high):
        is_zero = b.op("bool.and", "bool", b.compare("eq", low, zero), b.compare("eq", high, sign))
        return b.op("select", "u32", is_zero, zero, high)

    ph = normalized_high("p_lo", "p_hi")
    lh = normalized_high("lower_lo", "lower_hi")
    uh = normalized_high("upper_lo", "upper_hi")
    half, one = b.constant(0x3FE00000), b.constant(0x3FF00000)

    def greater_boundary(low, high, boundary):
        above_equal_high = b.op("bool.and", "bool", b.compare("eq", high, boundary), b.compare("ne", low, zero))
        return b.any(b.compare("gt", high, boundary), above_equal_high)

    p_bad = greater_boundary("p_lo", ph, one)
    lower_bad = greater_boundary("lower_lo", lh, half)
    upper_bad = b.any(b.compare("lt", uh, half), greater_boundary("upper_lo", uh, one))
    bad = b.mask([(1, p_bad), (2, lower_bad), (4, upper_bad)])

    def less(low1, high1, low2, high2):
        low_less_when_equal = b.op("bool.and", "bool", b.compare("eq", high1, high2), b.compare("lt", low1, low2))
        return b.any(b.compare("lt", high1, high2), low_less_when_equal)

    negative = less("p_lo", ph, "lower_lo", lh)
    positive = less("upper_lo", uh, "p_lo", ph)
    result = b.op("select", "u32", positive, b.constant(5), zero)
    result = b.op("select", "u32", negative, b.constant(4), result)
    failure = b.op("bit.or", "u32", sign, bad)
    result = b.op("select", "u32", b.compare("ne", bad, zero), failure, result)
    return b.finish(result)


def raw(value):
    return int.from_bytes(struct.pack("<d", value), "little")


def floating(word):
    return struct.unpack("<d", word.to_bytes(8, "little"))[0]


def split(word):
    return [word & 0xFFFFFFFF, word >> 32]


def directed(value, upward):
    """Adjacent exact Fraction checks bind the nearest binary64 enclosure."""
    result = float(value)
    exact = F.from_float(result)
    if (upward and exact < value) or (not upward and exact > value):
        result = math.nextafter(result, math.inf if upward else -math.inf)
    previous = math.nextafter(result, -math.inf if upward else math.inf)
    if upward:
        assert F.from_float(previous) < value <= F.from_float(result)
    else:
        assert F.from_float(result) <= value < F.from_float(previous)
    return result


def utility_values(p, fee, eta, lam):
    """Compute utility from realized payoffs, independently of threshold algebra."""
    def u(reward):
        return reward - lam * max(F(0), -reward - eta)
    good, bad = u(F(1) - fee), u(F(-1) - fee)
    return [u(-fee), (1 - p) * good + p * bad, p * good + (1 - p) * bad]


def format_expected(words):
    """Independent decoded-float order; no integer bit-comparison implementation."""
    p, lower, upper = map(floating, words)
    failures = [not math.isfinite(p) or not 0 <= p <= 1,
                not math.isfinite(lower) or not 0 <= lower <= 0.5,
                not math.isfinite(upper) or not 0.5 <= upper <= 1]
    mask = sum(bit for bit, failure in zip((1, 2, 4), failures) if failure)
    if mask:
        return INVALID | mask
    return 4 if p < lower else 5 if p > upper else 0


def make_cases():
    cases, provenance, configurations = [], [], []

    def append(words, expected, origin):
        arguments = sum((split(word) for word in words), [])
        cases.append({"function": NAME, "arguments": arguments,
                      "expected": {"status": "returned", "values": [expected]}})
        provenance.append(origin)

    fees = [F(0), F(3, 5)]
    offsets = [F(-2), F(-1), F(-9, 10), F(-1, 2), F(0), F(1, 2), F(9, 10), F(1), F(2)]
    lambdas = [F(0), F(1, 4), F(1), F(4), F(20), F(2 ** 1023)]
    for fee, offset, lam in itertools.product(fees, offsets, lambdas):
        eta = fee - offset
        a, c, z = (max(F(0), offset + shift) for shift in (-1, 0, 1))
        scale = 1 + lam * (z - a) / 2
        penalty = lam * ((a + z) / 2 - c)
        assert scale >= 1 and penalty >= 0 and scale - penalty >= 1
        gamma = penalty / scale
        tminus, tplus = (1 - gamma) / 2, (1 + gamma) / 2
        lower, upper = directed(tminus, True), directed(tplus, False)
        assert 0 < lower <= 0.5 <= upper < 1
        config_index = len(configurations)
        configurations.append({"fee": str(fee), "eta": str(eta), "lambda": str(lam),
                               "A": str(scale), "rho": str(penalty),
                               "tau_minus": str(tminus), "tau_plus": str(tplus),
                               "lower_word_hex": f"{raw(lower):016x}", "upper_word_hex": f"{raw(upper):016x}"})
        pwords = {raw(p) for p in [0.0, -0.0, math.ulp(0.0), 0.25, 0.5, 0.75, 1.0]}
        for threshold in (lower, upper):
            pwords.update(raw(p) for p in [math.nextafter(threshold, -math.inf), threshold,
                                          math.nextafter(threshold, math.inf)] if 0 <= p <= 1)
        for pw in sorted(pwords):
            values = utility_values(F.from_float(floating(pw)), fee, eta, lam)
            chosen = max(range(3), key=lambda i: values[i])
            expected = (0, 4, 5)[chosen]
            words = (pw, raw(lower), raw(upper))
            assert format_expected(words) == expected
            append(words, expected, {"kind": "exact_realized_payoff_utility", "configuration": config_index,
                                     "utilities": [str(x) for x in values]})

    # These wider accepted pairs qualify the format contract only.
    for pw, lw, uw in itertools.product([raw(0.0), raw(-0.0), 1, raw(0.5), raw(1.0)],
                                        [raw(0.0), raw(-0.0), raw(0.5)], [raw(0.5), raw(1.0)]):
        words = (pw, lw, uw)
        append(words, format_expected(words), {"kind": "format_only"})
    boundaries = [0, 1 << 63, 1, 0x000FFFFFFFFFFFFF, 0x0010000000000000,
                  raw(0.5) - 1, raw(0.5), raw(0.5) + 1, raw(1.0) - 1, raw(1.0), raw(1.0) + 1,
                  0x7FEFFFFFFFFFFFFF, 0x8000000000000001, raw(-0.5), raw(-1.0),
                  0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000000,
                  0xFFF8000000000000, 0x7FF0000000000001, 0xFFFFFFFFFFFFFFFF]
    for index in range(3):
        for word in boundaries:
            words = [raw(0.5), raw(0.25), raw(0.75)]
            words[index] = word
            append(words, format_expected(words), {"kind": "domain_boundary", "field": index})
    for mask in range(1, 8):
        words = [0x7FF8000000000000 if mask & (1 << i) else raw((0.5, 0.25, 0.75)[i]) for i in range(3)]
        append(words, INVALID | mask, {"kind": "combined_invalid_fields", "mask": mask})
    return cases, provenance, configurations


def main():
    core, assembly = program()
    cases, provenance, configurations = make_cases()
    assert len(cases) < 4096
    files = {"selector.core.json": encoded(core), "selector.hia": assembly.encode(),
             "selector.workload.json": encoded({"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                                                  "warmup_iterations": 0, "repetitions": 1}),
             "EXPECTED_PROVENANCE.json": encoded({"configurations": configurations, "cases": provenance})}
    for name in ("objective.json", "cost_policy.json"):
        files[name] = (ROOT.parent / "hia_f64_primitives" / name).read_bytes()
    pins = {}
    for name, content in files.items():
        with (ROOT / name).open("xb") as stream:
            stream.write(content)
        pins[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    for name in ("build_inputs.py", "core_builder.py", "MATHEMATICS_ZH.md"):
        content = (ROOT / name).read_bytes()
        pins[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    protocol = {"schema": "wsp.f64.terminal-risk-selector.qualification.v1", "status": "FROZEN_NOT_EXECUTED",
                "source_pins": pins, "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
                "baseline_equals_candidate": True, "scope": "Terminal STOP/negative/positive exact-utility choice; no continuation or learned model.",
                "adoption_requested": False, "repetitions": 1, "warmups": 0, "cases": len(cases),
                "configurations": len(configurations), "operations": len(core["functions"][0]["blocks"][0]["ops"]),
                "per_context_budget": {"max_candidates": 2, "max_model_tokens": 0, "max_total_wall_ms": 3600000,
                                       "max_native_wall_ms": 60000, "max_memory_bytes": "268435456"},
                "model_forward_calls": 0, "training_steps": 0,
                "claims": "All-input Core-to-machine refinement only if independent retained-ELF checker proves it; utility equivalence additionally requires the bound threshold source and terminal action contract.",
                "comparison_contract": "Exact rational expected utility evaluated on binary64 p, not stepwise rounded F64 utility arithmetic.",
                "cost_scope": "Compiler, proof and entire frozen workload are counted; future invocation count zero; external model/discovery costs unknown."}
    payload = encoded(protocol)
    with (ROOT / "PROTOCOL_FROZEN.json").open("xb") as stream:
        stream.write(payload)
    print(json.dumps({"protocol_sha256": hashlib.sha256(payload).hexdigest(), "cases": len(cases),
                      "operations": protocol["operations"], "configurations": len(configurations), "source_pins": pins}))


if __name__ == "__main__":
    main()
