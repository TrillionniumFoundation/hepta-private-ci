"""Frozen, unexecuted checks; imports only the exact pinned reference bytes."""
import argparse
import hashlib
import json
import struct
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from pathlib import Path

CORE_SHA256 = "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a"
ZERO, ONE = "0000000000000000", "3ff0000000000000"
ETA_WORD = "3fe6666666666666"


def q(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


def bounds(record):
    return q(record["lower"]), q(record["upper"])


def record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def word(word_hex):
    value = struct.unpack(">d", bytes.fromhex(word_hex))[0]
    return Fraction(*value.as_integer_ratio())


def atom(count, continuation=ZERO, reward=0):
    return {"count": count, "reward_q32_raw": reward, "continuation_f64_bits": continuation}


def payload(eta, atoms, point=None):
    result = {"eta_f64_bits": eta, "atoms": atoms}
    if point is not None:
        result["point_f64_bits"] = point
    return result


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def decimal_reference(data):
    # Independent F64 decoding and correctly-rounded Decimal exp/ln, not core helpers.
    eta = word(data["eta_f64_bits"])
    xs = [(a["count"], Fraction(a["reward_q32_raw"], 1 << 32)
           + word(a["continuation_f64_bits"])) for a in data["atoms"]]
    center, n = min(x for _, x in xs), sum(c for c, _ in xs)
    with localcontext() as ctx:
        ctx.prec, ctx.Emin, ctx.Emax = 200, -999999, 999999
        low_sum = high_sum = Decimal(0)
        for count, x in xs:
            argument = -eta * (x - center)
            ctx.rounding = ROUND_FLOOR
            low_arg = Decimal(argument.numerator) / Decimal(argument.denominator)
            ctx.rounding = ROUND_CEILING
            high_arg = Decimal(argument.numerator) / Decimal(argument.denominator)
            ctx.rounding = ROUND_HALF_EVEN
            low_exp = low_arg.exp().next_minus()
            high_exp = high_arg.exp().next_plus()
            ctx.rounding = ROUND_FLOOR
            low_sum = low_sum + count * low_exp
            ctx.rounding = ROUND_CEILING
            high_sum = high_sum + count * high_exp
        ctx.rounding = ROUND_FLOOR
        zl = low_sum / n
        ctx.rounding = ROUND_CEILING
        zu = high_sum / n
        assert Decimal(0) < zl <= zu
        ctx.rounding = ROUND_HALF_EVEN
        log_l = zl.ln().next_minus()
        log_u = zu.ln().next_plus()
        return center - Fraction(log_u) / eta, center - Fraction(log_l) / eta


def run(core, report):
    calls = report["calls"]
    def success(name, data, reference=False):
        result = core["enclose"](encoded(data))
        item = {"name": name, "input": data, "result": result}
        calls.append(item)
        lower, upper = bounds(result["ce_interval"])
        assert 0 <= upper - lower <= Fraction(1, 1 << 100)
        assert result["candidate_accepted"] is False
        if reference:
            rl, ru = decimal_reference(data)
            item["independent_decimal_interval"] = {"lower": record(rl), "upper": record(ru)}
            assert lower <= rl <= ru <= upper
        return result

    constant = success("constant_exact", payload(
        ETA_WORD, [atom(3, "3fd0000000000000", 3 * (1 << 30))], ONE))
    assert bounds(constant["ce_interval"]) == (Fraction(1), Fraction(1))
    assert bounds(constant["f64_point"]["absolute_error"]) == (Fraction(0), Fraction(0))
    assert q(constant["eta_exact"]) == word(ETA_WORD) != Fraction(7, 10)
    base_data = payload(ONE, [atom(1), atom(2, ONE)], ZERO)
    base = success("count_one_two", base_data, True)
    bl, bu = bounds(base["ce_interval"])
    assert 0 < bl <= bu < Fraction(2, 3)
    assert bounds(base["f64_point"]["absolute_error"])[0] > 0
    shifted = success("exact_eighth_translation", payload(
        ONE, [atom(1, reward=1 << 29), atom(2, ONE, 1 << 29)]))
    assert bounds(shifted["ce_interval"]) == (bl + Fraction(1, 8), bu + Fraction(1, 8))
    assert shifted["partition_interval"] == base["partition_interval"]
    success("negative_center_f64_eta", payload(
        ETA_WORD, [atom(1, reward=-(1 << 30)), atom(3, "3fe0000000000000"),
                   atom(5, ONE, 1 << 30)]), True)
    success("upper_eta_total_and_u", payload(
        "4030000000000000", [atom(16383), atom(1, "4000000000000000")]), True)
    success("lower_eta_and_u", payload(
        "3f50000000000000", [atom(1), atom(1, "40e0000000000000")]), True)
    tiny = success("subnormal_continuation_admission", payload(
        ONE, [atom(1), atom(1, "0000000000000001")]))
    tl, tu = bounds(tiny["ce_interval"])
    assert 0 <= tl <= tu <= Fraction(1, 1 << 1074)
    split = success("split_count_and_negative_zero", payload(
        ONE, [atom(1, "8000000000000000"), atom(1, ONE), atom(1, ONE)]))
    assert split["ce_interval"] == base["ce_interval"]
    assert split["partition_interval"] == base["partition_interval"]
    # For the N=3 low/high reward law, largest-remainder Q32 lowers p(low) by 1/(3S).
    # e>2 implies a partition discrepancy >1/(6S), hence a positive CE discrepancy.
    report["count_vs_q32_analytic_partition_gap_lower"] = record(Fraction(1, 6 * (1 << 32)))
    report["groups"].append("eight_successful_enclosures_and_four_independent_references")

    invalid = [
        ("input_type", "not bytes", "input byte"),
        ("input_empty", b"", "input byte"),
        ("input_cap", b" " * (192 * 1024 + 1), "input byte"),
        ("json_malformed", b"{", "JSON input"),
        ("duplicate_key", b'{"eta_f64_bits":"x","eta_f64_bits":"y","atoms":[]}', "duplicate JSON key"),
        ("json_nan", encoded(payload(ONE, [atom(1)])).replace(b'"count":1', b'"count":NaN'),
         "nonfinite JSON constant"),
        ("payload_keys", encoded({"eta_f64_bits": ONE, "atoms": [atom(1)], "extra": 0}), "payload keys"),
        ("eta_word", encoded(payload("3FF0000000000000", [atom(1)])), "canonical F64 word"),
        ("eta_inf", encoded(payload("7ff0000000000000", [atom(1)])), "finite F64 word"),
        ("eta_zero", encoded(payload(ZERO, [atom(1)])), "eta domain"),
        ("eta_tiny", encoded(payload("0000000000000001", [atom(1)])), "eta domain"),
        ("eta_large", encoded(payload("4031000000000000", [atom(1)])), "eta domain"),
        ("empty_atoms", encoded(payload(ONE, [])), "atom count"),
        ("atom_cap", encoded(payload(ONE, [atom(1)] * 1025)), "atom count"),
        ("atom_keys", encoded(payload(ONE, [{"count": 1}])), "atom keys"),
        ("count_bool", encoded(payload(ONE, [atom(True)])), "positive bounded count"),
        ("count_zero", encoded(payload(ONE, [atom(0)])), "positive bounded count"),
        ("count_cap", encoded(payload(ONE, [atom(16385)])), "positive bounded count"),
        ("total_cap", encoded(payload(ONE, [atom(8193), atom(8193)])), "total count"),
        ("reward_float", encoded(payload(ONE, [atom(1, reward=1.0)])), "fitted Q32 reward domain"),
        ("integer_token", encoded(payload(ONE, [atom(1, reward=10 ** 12)])), "integer token length"),
        ("reward_cap", encoded(payload(ONE, [atom(1, reward=(1 << 32) + 1)])), "fitted Q32 reward domain"),
        ("continuation_nan", encoded(payload(ONE, [atom(1, "7ff8000000000000")])), "finite F64 word"),
        ("payoff_cap", encoded(payload(ONE, [atom(1, "4140000000000000")])), "payoff domain"),
        ("u_cap", encoded(payload("4030000000000000", [atom(1), atom(1, "4008000000000000")])),
         "centered exponent domain"),
        ("point_inf", encoded(payload(ONE, [atom(1)], "7ff0000000000000")), "finite F64 word"),
    ]
    for name, raw, expected in invalid:
        try:
            core["enclose"](raw)
        except core["Rejected"] as exc:
            actual = str(exc)
            report["rejections"].append({"name": name, "expected": expected, "actual": actual,
                "input_sha256": hashlib.sha256(raw).hexdigest() if type(raw) is bytes else None})
            assert expected in actual
        else:
            raise AssertionError("accepted invalid input: " + name)
    assert len(calls) == 8 and len(report["rejections"]) == 26
    report["groups"].append("twenty_six_fixed_rejections")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = {"schema": "empirical-entropic-interval-check-v1", "passed": False,
              "core_expected_sha256": CORE_SHA256, "calls": [], "rejections": [], "groups": [],
              "new_samples": 0, "model_calls": 0, "rust_calls": 0, "old_gate_reruns": 0,
              "population_guarantee_established": False, "production_adopted": False,
              "candidate_accepted": False}
    try:
        raw = args.core.read_bytes()
        report["core_before_sha256"] = hashlib.sha256(raw).hexdigest()
        assert report["core_before_sha256"] == CORE_SHA256
        core = {"__name__": "empirical_entropic_interval_reference"}
        exec(compile(raw, str(args.core), "exec"), core)
        run(core, report)
        report["core_after_sha256"] = hashlib.sha256(args.core.read_bytes()).hexdigest()
        assert report["core_after_sha256"] == CORE_SHA256
        report["passed"] = True
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
    output = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(output) > 256 * 1024:
        raise ValueError("bounded verification output")
    with args.output.open("xb") as stream:
        stream.write(output)
    print(json.dumps({"passed": report["passed"], "calls": len(report["calls"]),
                      "rejections": len(report["rejections"])}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
