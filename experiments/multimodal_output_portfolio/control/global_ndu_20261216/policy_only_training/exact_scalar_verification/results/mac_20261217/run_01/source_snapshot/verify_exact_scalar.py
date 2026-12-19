"""Frozen synthetic engineering checks; no actor, sampler, RNG or real trial."""
import time
START = time.monotonic()
import argparse
import decimal
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import traceback
import types

MODULE_PIN = {"bytes": 8100, "sha256": "6259ce48c7b36f171a436a404eb5ad58c3ac950e7636f9774b8771df3b2def0f",
              "git_blob": "d797abc1679362e844f1251bda79dde2a30891e3"}
PROOF_PIN = {"bytes":12657,"sha256":"eaa1d02686db7121365bf61843e3bd78f283ae9d7deef193bb55ebf04d06908f","git_blob":"c2b79935dafff4d4651ad912f0425dada1b56973"}
AUXILIARY_PIN = {"bytes":4065,"sha256":"3786d4621160051ad2d4deceae342002d251aba07e1352ee0410aff178eb4ed4","git_blob":"d48744c03790f44fc60de40bf40ae367abf7b8a9"}
LOWER = "-0x1.eb851eb851eb8p-3"
UPPER = "0x1.0000000000000p+0"
PRECISIONS = (110, 170)
ETA = Fraction(7, 10)
JSON_CAP = 2 * 1024**2
GROUPS = ("decimal_enclosures", "full_fixed_cohort", "comparison_signs", "f64_words", "domain_rejections")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read_source(path, pin=None):
    p = Path(path).absolute()
    need(p == p.resolve(strict=True) and not p.is_symlink(), "source canonical path")
    s = p.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= 1024**2, "source file/cap")
    raw = p.read_bytes()
    if pin is not None:
        need(identity(raw) == pin, "frozen source identity: " + p.name)
    return raw


def save(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= JSON_CAP, "per JSON output cap")
    need(sum(p.stat().st_size for p in path.parent.iterdir() if p.is_file()) + len(raw)
         <= 11 * 1024**2, "aggregate child JSON output cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return identity(raw)


def enc(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def box(value):
    return {"lower": enc(value[0]), "upper": enc(value[1])}


def rat(value):
    need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"}, "rational fields")
    n, d = int(value["numerator_hex"], 16), int(value["denominator_hex"], 16)
    need(d > 0 and hex(n) == value["numerator_hex"] and hex(d) == value["denominator_hex"], "rational encoding")
    q = Fraction(n, d)
    need(q.numerator == n and q.denominator == d, "rational not reduced")
    return q


def interval(value):
    need(type(value) is dict and set(value) == {"lower", "upper"}, "interval fields")
    result = rat(value["lower"]), rat(value["upper"])
    need(result[0] <= result[1], "reversed output interval")
    return result


def f64_exact(word):
    """Independent IEEE754 bit decomposition; not Fraction.from_float."""
    bits = struct.unpack(">Q", struct.pack(">d", word))[0]
    sign, exponent, mantissa = (-1 if bits >> 63 else 1), (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(exponent != 2047, "nonfinite bit decomposition")
    if exponent == 0:
        return Fraction(sign * mantissa, 1 << 1074)
    shift = exponent - 1023 - 52
    numerator = sign * ((1 << 52) + mantissa)
    return Fraction(numerator * (1 << shift), 1) if shift >= 0 else Fraction(numerator, 1 << -shift)


def to_decimal(q, precision, rounding):
    with localcontext() as ctx:
        ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin = precision, rounding, 999999, -999999
        return Decimal(q.numerator) / Decimal(q.denominator)


def oracle(q, operation, precision):
    """Directed input conversion, correctly rounded Decimal function, +/- one neighbor."""
    if (operation == "exp" and q == 0) or (operation == "sqrt" and q == 0):
        value = Fraction(1) if operation == "exp" else Fraction(0)
        return value, value
    lo = to_decimal(q, precision, ROUND_FLOOR)
    hi = to_decimal(q, precision, ROUND_CEILING)
    with localcontext() as ctx:
        ctx.prec, ctx.rounding, ctx.Emax, ctx.Emin = precision, ROUND_HALF_EVEN, 999999, -999999
        lower = ctx.next_minus(getattr(ctx, operation)(lo))
        upper = ctx.next_plus(getattr(ctx, operation)(hi))
    return Fraction(lower), Fraction(upper)


def enclosed(subject, reference, message):
    need(subject[0] <= reference[0] <= reference[1] <= subject[1], message)


def utility(word, precision=170):
    e = oracle(-ETA * f64_exact(word), "exp", precision)
    return (1 - e[1]) / ETA, (1 - e[0]) / ETA


def arithmetic(m, out):
    low = f64_exact(float.fromhex(LOWER))
    exp_inputs = (Fraction(-1), -ETA, Fraction(-1, 2), Fraction(-1, 64), Fraction(0),
                  Fraction(1, 64), Fraction(1, 2), ETA, Fraction(1), -ETA * low)
    log_inputs = (Fraction(1, 9), Fraction(1, 3), Fraction(1, 2), Fraction(3, 4), Fraction(15, 16))
    sqrt_inputs = (Fraction(0), Fraction(1), Fraction(4), Fraction(1, 4), Fraction(1, 9),
                   Fraction(2), Fraction(3, 7), Fraction(1, 1 << 200),
                   Fraction((1 << 80) - 1, 1 << 80)**2)
    rows = []
    for precision in PRECISIONS:
        for x in exp_inputs:
            got, ref = m._exp_interval(x), oracle(x, "exp", precision)
            enclosed(got, ref, "exp Decimal containment")
            rows.append({"operation": "exp", "precision": precision, "input": enc(x),
                         "subject": box(got), "oracle": box(ref)})
        for t in log_inputs:
            q = (1 + t) / (1 - t)
            got, ref = m._positive_log_interval(t), oracle(q, "ln", precision)
            enclosed(got, ref, "log Decimal containment")
            rows.append({"operation": "atanh_log", "precision": precision, "input": enc(t),
                         "subject": box(got), "oracle": box(ref)})
        got, ref = m._log40_interval(), oracle(Fraction(40), "ln", precision)
        enclosed(got, ref, "log40 Decimal containment")
        rows.append({"operation": "log40", "precision": precision, "subject": box(got), "oracle": box(ref)})
        for x in sqrt_inputs:
            got, ref = m._sqrt_interval(x), oracle(x, "sqrt", precision)
            need(got[0] >= 0 and got[0]**2 <= x <= got[1]**2, "exact sqrt square inequalities")
            need(got[1] - got[0] <= Fraction(1, 1 << 80), "sqrt grid width")
            if got[0] == got[1]:
                need(got[0]**2 == x and ref[0] <= got[0] <= ref[1], "exact square/Decimal check")
            else:
                enclosed(got, ref, "sqrt Decimal containment")
            rows.append({"operation": "sqrt", "precision": precision, "input": enc(x),
                         "subject": box(got), "oracle": box(ref), "exact_grid_square": got[0] == got[1]})
    need(len(rows) == 50, "fixed arithmetic row count")
    save(out / "arithmetic.json", {"rows": rows, "count": 50, "precisions": list(PRECISIONS)})
    return {"name": GROUPS[0], "passed": True, "rows": 50}


def fixed_inputs():
    c = [float(Fraction(16 + ((p + r) % 17), 64)) for p in range(16) for r in range(64)]
    b = [float(Fraction((2 * p + 3 * r) % 13, 64)) for p in range(16) for r in range(64)]
    s = [float(Fraction(p - 8, 64)) for p in range(16)]
    c[0], c[63], b[1023], s[15] = 1.0, -0.0, float.fromhex(LOWER), 1.0
    return c, b, s


def cohort(m, out, auxiliary):
    c, b, s = fixed_inputs()
    inputs = {name: [x.hex() for x in values] for name, values in
              (("candidate", c), ("incumbent", b), ("static_stop", s))}
    save(out / "synthetic_input_words.json", {"source": "fixed engineering formula, not data or RNG",
         "bounds": [LOWER, UPPER], "words": inputs})
    calls, original = [], m._comparison
    class Indexed:
        def __init__(self, values):
            self.values, self.indices = values, []
        def __getitem__(self, index):
            self.indices.append(index)
            return self.values[index]
    def observed(current, baseline, radius, *, static):
        indexed = Indexed(baseline)
        result = original(current, indexed, radius, static=static)
        expected = [p for p in range(16) for _ in range(64)] if static else list(range(1024))
        need(indexed.indices == expected and len(current) == 1024, "actual comparison index sequence")
        calls.append({"static": static, "baseline_length": len(baseline), "indices": indexed.indices})
        return result
    m._comparison = observed
    try:
        result = m.teacher_scalar_reference(c, b, s, bounds=[float.fromhex(LOWER), 1.0])
    finally:
        m._comparison = original
    save(out / "module_result.json", result)
    need([(x["static"], x["baseline_length"]) for x in calls] == [(False, 1024), (True, 16)],
         "actual complete-cohort comparison calls")
    need(result["input_return_words"] == inputs and result["arithmetic_complete"] is True, "word snapshot/result")
    need(result["accepted"] is False and result["actual_input_independence_proved"] is False
         and result["totalized_execution_target_proved"] is False
         and result["current_frozen_trial_acceptance_modified"] is False, "no false acceptance")
    need(rat(result["reference_eta"]) == ETA and rat(result["reference_center"]) == 0
         and result["runtime_eta_word_not_identical_to_reference"] == float(0.7).hex(), "reference risk/center")
    cache = {}
    def u(x):
        key = x.hex()
        if key not in cache:
            cache[key] = utility(x)
        return cache[key]
    ulo, uhi = u(float.fromhex(LOWER)), u(1.0)
    width = uhi[0] - ulo[1], uhi[1] - ulo[0]
    log40 = oracle(Fraction(40), "ln", 170)
    root = oracle(log40[0] / 2048, "sqrt", 170)[0], oracle(log40[1] / 2048, "sqrt", 170)[1]
    radius = 2 * width[0] * root[0], 2 * width[1] * root[1]
    for name, ref in (("utility_width_interval", width), ("log40_interval", log40),
                      ("sqrt_log40_over_2N_interval", root), ("hoeffding_radius_interval", radius)):
        enclosed(interval(result[name]), ref, "full-cohort " + name)
    rows, edges = [], []
    for label, base in (("incumbent", b), ("static_stop", s)):
        pairs = [(u(c[p * 64 + r])[0] - u(base[p if label == "static_stop" else p * 64 + r])[1],
                  u(c[p * 64 + r])[1] - u(base[p if label == "static_stop" else p * 64 + r])[0])
                 for p in range(16) for r in range(64)]
        mean = sum((x[0] for x in pairs), Fraction(0)) / 1024, sum((x[1] for x in pairs), Fraction(0)) / 1024
        got = result["comparisons"][label]
        subject_mean, subject_radius = interval(got["empirical_mean_utility_difference_interval"]), interval(result["hoeffding_radius_interval"])
        enclosed(subject_mean, mean, "paired Decimal mean " + label)
        bound = rat(got["conditional_hoeffding_gain_lower"])
        need(bound == subject_mean[0] - subject_radius[1]
             and bound <= mean[0] - radius[1]
             and got["scalar_lower_is_strictly_positive"] == (bound > 0), "lower bound/sign " + label)
        need(got["pair_count"] == 1024 and got["pair_order"] == "prompt_major_replica_minor"
             and got["accepted"] is False and got["probabilistic_and_totalization_contract_verified"] is False,
             "comparison scope " + label)
        rows.append({"name": label, "oracle_mean": box(mean), "subject_mean": box(subject_mean),
                     "reported_lower": enc(bound), "oracle_mean_minus_radius": box((mean[0] - radius[1], mean[1] - radius[0]))})
        for index in (0, 63, 64, 1023):
            baseline_index = index // 64 if label == "static_stop" else index
            actual_pair = m._utility_interval(f64_exact(c[index])), m._utility_interval(f64_exact(base[baseline_index]))
            pair = actual_pair[0][0] - actual_pair[1][1], actual_pair[0][1] - actual_pair[1][0]
            enclosed(pair, pairs[index], "boundary pair")
            edges.append({"comparison": label, "index": index, "baseline_index": baseline_index,
                          "candidate_word": c[index].hex(), "baseline_word": base[baseline_index].hex(),
                          "subject_pair": box(pair), "oracle_pair": box(pairs[index])})
    original_digest = identity(json.dumps(result, sort_keys=True, allow_nan=False).encode())
    auxiliary_result = auxiliary.static_baseline_auxiliary(result)
    need(identity(json.dumps(result, sort_keys=True, allow_nan=False).encode()) == original_digest,
         "auxiliary changed original scalar report")
    transfer = Fraction(1, 10 * (1 << 52))
    need(ETA - f64_exact(0.7) == 2 * transfer
         and rat(auxiliary_result["eta_word_transfer_budget"]) == transfer
         and auxiliary_result["accepted"] is False
         and auxiliary_result["base_execution_identity_verified"] is False
         and auxiliary_result["independence_and_totalization_verified"] is False
         and auxiliary_result["original_trial_or_base_report_modified"] is False,
         "auxiliary scope and exact eta-word transfer")
    for label, divisor in (("incumbent", 1), ("static_stop", 2)):
        item = auxiliary_result["comparisons"][label]
        expected_radius = interval(result["hoeffding_radius_interval"])[1] / divisor
        expected_lower = interval(result["comparisons"][label]["empirical_mean_utility_difference_interval"])[0] - expected_radius
        need(rat(item["auxiliary_radius_upper"]) == expected_radius
             and rat(item["conditional_gain_lower_eta_7_over_10"]) == expected_lower
             and rat(item["conditional_gain_lower_eta_f64_as_exact_real"]) == expected_lower - transfer
             and item["reference_scalar_lower_is_positive"] == (expected_lower > 0)
             and item["eta_word_scalar_lower_is_positive"] == (expected_lower - transfer > 0)
             and item["accepted"] is False, "same-cohort auxiliary arithmetic " + label)
    save(out / "auxiliary_result.json", auxiliary_result)
    save(out / "paired_reference.json", {"oracle_radius": box(radius), "comparisons": rows,
         "boundary_pairs": edges, "actual_baseline_accesses": calls, "actual_cohort_calls": 1,
         "source": "synthetic engineering input; no inference about training or statistical independence"})
    return {"name": GROUPS[1], "passed": True, "cohort_calls": 1, "comparisons": 2,
            "recorded_pair_indices": 2048, "boundary_pairs": 8, "input_words": 2064, "auxiliary_comparisons": 2}


def signs(m):
    rows = []
    for name, current, reference, static, expected in (
        ("positive", Fraction(3, 4), Fraction(1, 4), False, Fraction(3, 8)),
        ("zero_mean", Fraction(1, 4), Fraction(1, 4), False, Fraction(-1, 8)),
        ("negative", Fraction(1, 4), Fraction(3, 4), True, Fraction(-5, 8))):
        result = m._comparison([(current, current)] * 1024,
             [(reference, reference)] * (16 if static else 1024), (Fraction(1, 16), Fraction(1, 8)), static=static)
        need(interval(result["empirical_mean_utility_difference_interval"]) == (current-reference, current-reference)
             and rat(result["conditional_hoeffding_gain_lower"]) == expected
             and result["scalar_lower_is_strictly_positive"] == (expected > 0) and result["accepted"] is False,
             "analytic comparison sign")
        rows.append({"case": name, "result": result})
    return {"name": GROUPS[2], "passed": True, "cases": 3, "rows": rows}


def words(m):
    words = [0.0, -0.0, float.fromhex("0x0.0000000000001p-1022"),
             float.fromhex("0x1.0000000000000p-1022"), float.fromhex(LOWER), 1.0]
    values, saved = m._returns(words, 6, "word_admission", (f64_exact(float.fromhex(LOWER)), Fraction(1)))
    need(saved == [x.hex() for x in words], "F64 sign/word snapshot")
    rows = []
    for word, value in zip(words, values):
        expected = f64_exact(word)
        need(m._f64(word, "word") == expected == value and rat(m._rational(value)) == expected, "IEEE word decode")
        rows.append({"word": word.hex(), "exact": enc(value)})
    return {"name": GROUPS[3], "passed": True, "cases": 6, "rows": rows,
            "subnormal_scope": "admission and exact encoding only, not tiny-argument exponential execution"}


def rejections(m):
    c, b, s = fixed_inputs()
    bounds = [float.fromhex(LOWER), 1.0]
    def call(candidate=None, incumbent=None, static=None, bound=None):
        return m.teacher_scalar_reference(c if candidate is None else candidate,
            b if incumbent is None else incumbent, s if static is None else static,
            bounds=bounds if bound is None else bound)
    def replace(values, value):
        result = list(values)
        result[0] = value
        return result
    lower_bad, upper_bad = float.fromhex("-0x1.eb851eb851eb9p-3"), float.fromhex("0x1.0000000000001p+0")
    cases = [
        ("bounds_type", lambda: call(bound="xx"), ValueError),
        ("bounds_length", lambda: call(bound=bounds[:1]), ValueError),
        ("lower_word", lambda: call(bound=[lower_bad, 1.0]), ValueError),
        ("upper_word", lambda: call(bound=[bounds[0], upper_bad]), ValueError),
        ("lower_int", lambda: call(bound=[0, 1.0]), ValueError),
        ("upper_bool", lambda: call(bound=[bounds[0], True]), ValueError),
        ("lower_nan", lambda: call(bound=[float("nan"), 1.0]), ValueError),
        ("upper_inf", lambda: call(bound=[bounds[0], float("inf")]), ValueError),
        ("candidate_short", lambda: call(candidate=c[:-1]), ValueError),
        ("candidate_long", lambda: call(candidate=c+[0.0]), ValueError),
        ("incumbent_short", lambda: call(incumbent=b[:-1]), ValueError),
        ("static_short", lambda: call(static=s[:-1]), ValueError),
        ("static_long", lambda: call(static=s+[0.0]), ValueError),
        ("candidate_iterator", lambda: call(candidate=iter(c)), ValueError),
        ("incumbent_dict", lambda: call(incumbent={}), ValueError),
        ("candidate_int", lambda: call(candidate=replace(c, 0)), ValueError),
        ("candidate_bool", lambda: call(candidate=replace(c, False)), ValueError),
        ("candidate_fraction", lambda: call(candidate=replace(c, Fraction(0))), ValueError),
        ("candidate_decimal", lambda: call(candidate=replace(c, Decimal(0))), ValueError),
        ("candidate_nan", lambda: call(candidate=replace(c, float("nan"))), ValueError),
        ("candidate_pos_inf", lambda: call(candidate=replace(c, float("inf"))), ValueError),
        ("candidate_neg_inf", lambda: call(candidate=replace(c, -float("inf"))), ValueError),
        ("incumbent_nan", lambda: call(incumbent=replace(b, float("nan"))), ValueError),
        ("static_nan", lambda: call(static=replace(s, float("nan"))), ValueError),
        ("candidate_below", lambda: call(candidate=replace(c, lower_bad)), ValueError),
        ("candidate_above", lambda: call(candidate=replace(c, upper_bad)), ValueError),
        ("exp_float", lambda: m._exp_interval(0.0), ValueError),
        ("exp_high", lambda: m._exp_interval(Fraction(1001, 1000)), ValueError),
        ("exp_low", lambda: m._exp_interval(Fraction(-1001, 1000)), ValueError),
        ("log_float", lambda: m._positive_log_interval(0.5), ValueError),
        ("log_zero", lambda: m._positive_log_interval(Fraction(0)), ValueError),
        ("log_one", lambda: m._positive_log_interval(Fraction(1)), ValueError),
        ("log_negative", lambda: m._positive_log_interval(Fraction(-1, 2)), ValueError),
        ("sqrt_float", lambda: m._sqrt_interval(1.0), ValueError),
        ("sqrt_negative", lambda: m._sqrt_interval(Fraction(-1)), ValueError),
        ("reversed_interval", lambda: m._interval((Fraction(1), Fraction(0))), ArithmeticError)]
    need(len(cases) == 36, "fixed rejection count")
    rows = []
    for name, function, expected in cases:
        try:
            function()
        except expected as error:
            rows.append({"case": name, "exception_type": type(error).__name__, "message": str(error)})
        else:
            raise ValueError("missing expected rejection: " + name)
    return {"name": GROUPS[4], "passed": True, "cases": 36, "rows": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", required=True)
    parser.add_argument("--proof", required=True)
    parser.add_argument("--auxiliary", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verifier-sha256", required=True)
    args = parser.parse_args()
    out = Path(args.output).absolute()
    out.mkdir(mode=0o700)
    report = {"schema": "hepta.exact-scalar.synthetic-engineering.v1", "passed": False,
              "groups": [], "source_before": {}, "source_after": {}, "actual_scientific_trials": 0,
              "rng_calls": 0, "actual_training_artifacts_read": False, "statistical_acceptance": False}
    paths = {"module": Path(args.module), "proof": Path(args.proof),
             "auxiliary": Path(args.auxiliary), "verifier": Path(__file__)}
    try:
        need(sys.version_info[:3] == (3, 9, 6) and sys.platform == "darwin"
             and sys.flags.isolated == 1 and sys.flags.optimize == 0, "frozen Mac Python profile")
        limits = {"python": sys.version, "platform": sys.platform, "isolated": sys.flags.isolated,
                  "optimize": sys.flags.optimize, "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "core": list(resource.getrlimit(resource.RLIMIT_CORE)),
                  "address_space": list(resource.getrlimit(resource.RLIMIT_AS)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
                  "decimal_version": decimal.__version__, "libmpdec_version": decimal.__libmpdec_version__}
        need(limits["cpu"] == [45, 46] and limits["core"] == [0, 0] and limits["nice"] == 15, "actual child limits")
        save(out / "started.json", limits)
        raw = read_source(paths["module"], MODULE_PIN)
        proof = read_source(paths["proof"], PROOF_PIN)
        auxiliary_raw = read_source(paths["auxiliary"], AUXILIARY_PIN)
        own = read_source(paths["verifier"])
        need(identity(own)["sha256"] == args.verifier_sha256, "verifier identity")
        report["source_before"] = {name: identity(value) for name, value in (("module", raw), ("proof", proof), ("auxiliary", auxiliary_raw), ("verifier", own))}
        module = types.ModuleType("frozen_exact_scalar")
        module.__file__ = str(paths["module"])
        exec(compile(raw, str(paths["module"]), "exec"), module.__dict__)
        auxiliary = types.ModuleType("frozen_static_auxiliary")
        auxiliary.__file__ = str(paths["auxiliary"])
        exec(compile(auxiliary_raw, str(paths["auxiliary"]), "exec"), auxiliary.__dict__)
        for function in (arithmetic, cohort, signs, words, rejections):
            row = (arithmetic(module, out) if function is arithmetic else
                   cohort(module, out, auxiliary) if function is cohort else function(module))
            report["groups"].append(row)
            print(json.dumps({"group": row["name"], "passed": row["passed"]}), flush=True)
        need([x["name"] for x in report["groups"]] == list(GROUPS), "fixed group order")
        report["passed"] = True
    except BaseException as error:
        report["error_type"], report["error"] = type(error).__name__, str(error)
        report["traceback"] = traceback.format_exc()
    finally:
        try:
            report["source_after"] = {name: identity(read_source(path)) for name, path in paths.items()}
            need(report["source_before"] == report["source_after"], "source changed")
        except BaseException as error:
            report["passed"] = False
            report["source_error"] = type(error).__name__ + ": " + str(error)
        report["elapsed_seconds_before_publication"] = time.monotonic() - START
        save(out / "verification.json", report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
