"""Targeted inverse-Mills hardening; preserve the original full-grid result."""
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import time
import traceback

import mpmath as mp
import numpy as np

import model
import oracles

HERE = Path(__file__).resolve().parent


def reference(x, mu, sigma, date):
    x, mu, sig, t = map(mp.mpf, (x, mu, sigma, date))
    f = oracles.cdf(x, mu, sig, t)
    root = mp.sqrt(t)
    a = -(x+mu*t)/(sig*root)
    c = -(x-mu*t)/(sig*root)
    phi_ratio = mp.exp(-a*a/2)/mp.sqrt(2*mp.pi)/f
    b_ratio = mp.exp(-2*mu*x/sig**2)*mp.erfc(-c/mp.sqrt(2))/(2*f)
    partial = [-2*phi_ratio/(sig*root)-2*mu*b_ratio/sig**2,
               -2*x*b_ratio/sig**2,
               2*x*phi_ratio/(sig**2*root)+4*mu*x*b_ratio/sig**3,
               x*phi_ratio/(sig*t*root)]
    return float(mp.log(f)), np.asarray(partial, dtype=float)


def scaled(first, second):
    a, b = np.asarray(first, dtype=float), np.asarray(second, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        return math.inf
    return float(np.max(np.abs(a-b)/(1+np.abs(b))))


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE/"MILLS_HARDENING_PROTOCOL.json").read_text())
    mp.mp.dps = protocol["dps"]
    spec = importlib.util.spec_from_file_location("old_first_passage_model", HERE/"archive_v1/model.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    checks, rows, full = [], [], []
    def check(name, predicate, detail=None):
        checks.append(dict(name=name, passed=bool(predicate), detail=detail))
    result = dict(schema="hepta.hcsn.first-passage.mills-hardening.results.v2",
        parent_result_sha256=hashlib.sha256((HERE/"RESULTS.local.v1.json").read_bytes()).hexdigest(),
        source_sha256={n: hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in
                       ["model.py", "qualify_mills.py", "MILLS_HARDENING_PROTOCOL.json", "oracles.py", "archive_v1/model.py"]})
    try:
        grid = itertools.product(protocol["distances"], protocol["drifts"], protocol["sigmas"],
                                 protocol["remaining_times"])
        for i, args in enumerate(grid):
            target, jac = reference(*args)
            actual, observed = model._hit(*args)
            error, jerror = scaled(actual, target), scaled(observed, jac)
            check(f"log_probability:{i}", error <= protocol["scaled_value_gate"], error)
            check(f"conditional_derivative:{i}", jerror <= protocol["scaled_log_derivative_gate"], jerror)
            record = dict(inputs=args, log_probability=actual, scaled_log_error=error,
                          scaled_jacobian_error=jerror)
            try:
                _, prior = old._hit(*args)
                prior_error = scaled(prior, jac)
                record["original_scaled_jacobian_error"] = prior_error if math.isfinite(prior_error) else "nonfinite"
            except Exception as error:
                record["original_exception"] = type(error).__name__+": "+str(error)
            rows.append(record)
        for i, args in enumerate(protocol["full_model_cases"]):
            actual = model.evaluate(*args)
            target = oracles.evaluate(args)
            error = scaled(actual["value"], target)
            check(f"full_count_values:{i}", error <= protocol["scaled_value_gate"], error)
            check(f"full_count_finite_jacobian:{i}", np.isfinite(actual["jacobian"]).all())
            record = dict(inputs=args, value=actual["value"].tolist(), scaled_error=error)
            try:
                prior = old.evaluate(*args)
                record["original_value_error"] = scaled(prior["value"], target)
            except Exception as error:
                record["original_exception"] = type(error).__name__+": "+str(error)
            full.append(record)
    except Exception:
        result["execution_error"] = traceback.format_exc()
    result.update(checks=checks, check_count=len(checks), cases=rows, full_model_cases=full,
                  passed=all(c["passed"] for c in checks) and "execution_error" not in result,
                  elapsed_seconds=time.perf_counter()-started,
                  failed=[c for c in checks if not c["passed"]])
    with (HERE/"RESULTS.mills_hardening.v2.json").open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k: result[k] for k in ["passed", "check_count", "failed", "elapsed_seconds"]}))
    if "execution_error" in result:
        print(result["execution_error"])
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
