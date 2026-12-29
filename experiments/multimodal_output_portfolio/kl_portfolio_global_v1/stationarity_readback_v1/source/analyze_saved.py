#!/usr/bin/env python3
"""Strict rational stationarity bounds from already verified saved KL output.

No candidate imports, model calls, exp, log, finite differences or optimizer runs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from fractions import Fraction as F
import resource
import signal
import time
import traceback
import zipfile

ARCHIVE_PIN = {"bytes": 729670, "sha256": "679d1e9857781fb9ca80c630a24694fe2a07679cc1fb941434f2e35d497e0e8c"}
READER_RESULT_PIN = {"bytes": 961, "sha256": "14717f9ecd32ce1a9e7c898015705e457a86f80fd6c946b3405fa4c897626cf6"}
FULL_RETURN_PIN = {"bytes": 393907, "sha256": "ca027c242830f184c356efc280c3e90e7cfd242578675763a4f762f98859bd0c"}
READER_SOURCE_SHA = "97ceabb7889e941e95771d82ab41f1d9fed9495518dfce2d7518a63e4f47ead4"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fraction(value):
    if type(value) is not dict or set(value) != {"$fraction"}:
        raise ValueError("Expected saved exact fraction")
    words = value["$fraction"]
    if type(words) is not list or len(words) != 2 or any(type(x) is not str or len(x) > 12000 for x in words):
        raise ValueError("Fraction shape or word cap")
    n, d = map(int, words)
    if d <= 0:
        raise ValueError("Fraction denominator")
    answer = F(n, d)
    if answer.numerator != n or answer.denominator != d:
        raise ValueError("Noncanonical fraction")
    return answer


def interval(value):
    if type(value) is not dict or set(value) != {"$interval"} or len(value["$interval"]) != 2:
        raise ValueError("Saved interval shape")
    lo, hi = map(fraction, value["$interval"])
    if lo > hi:
        raise ValueError("Reversed saved interval")
    return lo, hi


def tuple_values(value, decoder):
    if type(value) is not dict or set(value) != {"$tuple"}:
        raise ValueError("Saved tuple shape")
    return tuple(map(decoder, value["$tuple"]))


def exact(value):
    if isinstance(value, F):
        return {"$fraction": [str(value.numerator), str(value.denominator)]}
    if isinstance(value, (tuple, list)):
        return [exact(x) for x in value]
    if isinstance(value, dict):
        return {key: exact(item) for key, item in value.items()}
    return value


def save(path, value):
    raw = (json.dumps(exact(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if len(raw) > 1048576:
        raise ValueError("One MiB report bound")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError("Report readback")
    return {"path": path.name, **identity(raw)}


def analyze(archive, reader_result):
    archive_raw = archive.read_bytes()
    if identity(archive_raw) != ARCHIVE_PIN:
        raise ValueError("Actual ZIP identity")
    result_raw = reader_result.read_bytes()
    if identity(result_raw) != READER_RESULT_PIN:
        raise ValueError("Independent actual reader result identity")
    readback = json.loads(result_raw)
    if not (readback["passed"] is True and readback["error"] is None and readback["finalization_errors"] == []
            and readback["ordinary_audit_checks"] == 14768 and readback["source"]["sha256"] == READER_SOURCE_SHA
            and readback["candidate_imports"] == readback["new_exp_log_calls"] == readback["optimizer_reruns"] == 0):
        raise ValueError("Independent readback was not admitted")
    with zipfile.ZipFile(archive) as store:
        if len(store.infolist()) != 21 or store.getinfo("child/FULL_RETURN.json").file_size != FULL_RETURN_PIN["bytes"]:
            raise ValueError("Bounded actual ZIP member")
        body_raw = store.read("child/FULL_RETURN.json")
    if identity(body_raw) != FULL_RETURN_PIN:
        raise ValueError("Original full return identity")
    body = json.loads(body_raw)
    if not body["passed"] or set(body["case_results"]) != {"C01", "C02", "C03", "C04", "C05"}:
        raise ValueError("Fixed successful cases")
    cases = []
    for name in ("C01", "C02", "C03", "C04", "C05"):
        case = body["case_results"][name]
        context, candidate = case["context"], case["candidate"]
        problem = context["problem"]
        p = tuple_values(candidate["portfolio"], fraction)
        prior = tuple_values(problem["prior"], fraction)
        a = tuple_values(context["a"], interval)
        kl_terms = tuple_values(candidate["kl_terms"], interval)
        eta, tau = fraction(problem["eta"]), fraction(problem["tau"])
        if not (len(p) == len(prior) == len(a) == len(kl_terms) in (3, 5)
                and all(x > 0 for x in p + prior) and sum(p, F()) == sum(prior, F()) == 1
                and eta > 0 and tau > 0 and all(lo > 0 and hi >= lo for lo, hi in a)):
            raise ValueError("Interior fixed rational portfolio prerequisites")
        s_lo = sum((pi * ai[0] for pi, ai in zip(p, a)), F())
        s_hi = sum((pi * ai[1] for pi, ai in zip(p, a)), F())
        component_bounds = []
        for pi, (a_lo, a_hi), (kl_lo, kl_hi) in zip(p, a, kl_terms):
            # Existing reader already bound each kl_term to p_i*log(p_i/prior_i).
            log_lo, log_hi = kl_lo / pi, kl_hi / pi
            w_lo, w_hi = a_lo / s_hi, a_hi / s_lo
            g_lo = -w_hi / eta - tau * (log_hi + 1)
            g_hi = -w_lo / eta - tau * (log_lo + 1)
            component_bounds.append((g_lo, g_hi))
        residual_upper = (max(x[1] for x in component_bounds) - min(x[0] for x in component_bounds)) / 2
        if residual_upper < 0:
            raise ValueError("Residual cannot be negative")
        m = min(x[0] for x in a)
        upper = max(x[1] for x in a)
        gamma = tau - (upper - m) ** 2 / (4 * eta * m * upper)
        previous_gap = fraction(case["objective_gap_upper"])
        if gamma > 0:
            distance = min(F(2), residual_upper / gamma)
            value_gap = min(previous_gap, residual_upper ** 2 / (2 * gamma))
            risk_distance = min(F(2), (2 * upper / m) * distance)
        else:
            distance = value_gap = risk_distance = None
        cases.append({"case": name, "component_gradient_intervals": component_bounds,
                      "epsilon_upper": residual_upper, "gamma_lower": gamma,
                      "previous_global_gap_upper": previous_gap,
                      "unique_optimum_from_sufficient_condition": gamma > 0,
                      "stationarity_distribution_l1_upper": distance,
                      "combined_global_gap_upper": value_gap,
                      "stationarity_risk_gradient_l1_upper": risk_distance,
                      "no_policy_jacobian_error_claim": True})
    if identity(archive.read_bytes()) != ARCHIVE_PIN or identity(reader_result.read_bytes()) != READER_RESULT_PIN:
        raise ValueError("Read-only originals changed")
    return {"cases": cases, "archive": ARCHIVE_PIN, "full_return": FULL_RETURN_PIN,
            "independent_reader_result": READER_RESULT_PIN,
            "scope": "Saved original interval arithmetic and proved residual bounds; no new transcendental or optimizer calls",
            "formal_normal_previously_admitted_by_root": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--reader-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    source_pin = identity(Path(__file__).read_bytes())
    save(args.output / "REQUEST.json", {"source": source_pin, "archive": str(args.archive),
         "reader_result": str(args.reader_result), "new_exp_log_calls": 0, "optimizer_calls": 0})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("30 second read bound")))
    signal.alarm(30)
    started = time.monotonic()
    report = error = None
    try:
        report = analyze(args.archive, args.reader_result)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
    unchanged = identity(Path(__file__).read_bytes()) == source_pin
    report_pin = save(args.output / "SAVED_BOUNDS.json", report)
    result = {"schema": "ndu.kl-portfolio.stationarity-readback.v1", "passed": error is None and unchanged,
              "error": error, "source_before_after_equal": unchanged, "source": source_pin,
              "report": report_pin, "wall_seconds": time.monotonic() - started,
              "candidate_imports": 0, "new_exp_log_calls": 0, "optimizer_calls": 0,
              "scope": "read-only consequence of already saved rigorous intervals"}
    pin = save(args.output / "RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "result": pin, "error": error}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
