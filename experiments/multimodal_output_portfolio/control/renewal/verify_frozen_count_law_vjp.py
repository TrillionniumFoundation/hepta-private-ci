"""Frozen 90-digit finite-difference witnesses for physical reset-law VJP."""
import argparse
import hashlib
import itertools
import json
import math
import platform
from pathlib import Path
import resource
import sys
import time
import traceback

import mpmath as mp
import numpy as np
import scipy
from frozen_count_law_vjp import PARAMETERS, count_ce_vjp

COUNT_TERMS = 128
MP_DIGITS = 90
STEPS = ("1e-18", "1e-22")
GEOMETRIES = list(itertools.product((-.2, .2), (-.6, .8), (.4, .9)))
GEOMETRIES = [(*x, .9, .8) for x in GEOMETRIES]
GEOMETRIES += [(0., 0., .7, 1., 1.), (0., 1.2, .1, 1., 1.)]
REWARDS = (-.6, .6)
ETAS = (0., 1e-12, .7, 4.)
COUNTERS = dict(reference_hit_cdf_calls=0, reference_distributions=0,
                reference_value_evaluations=0, finite_difference_comparisons=0)


def write_json(path, data):
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False,
                                    allow_nan=False)+"\n", encoding="utf-8")
    temporary.replace(path)


def reference_distribution(x):
    """Direct reflection CDF; independent of the F64 gradient implementation."""
    v, mu, sigma, b, t = x
    a = sigma*mp.sqrt(t)
    hit = []
    for n in range(1, COUNT_TERMS+2):
        d = n*b-v
        z, w = (mu*t-d)/a, (-mu*t-d)/a
        hit.append(mp.erfc(-z/mp.sqrt(2))/2
                   +mp.exp(2*mu*d/sigma**2)*mp.erfc(-w/mp.sqrt(2))/2)
        COUNTERS["reference_hit_cdf_calls"] += 1
    probability = [1-hit[0]]+[hit[n-1]-hit[n] for n in range(1, COUNT_TERMS+1)]
    if min(probability) < 0:
        raise ArithmeticError("high-precision probability ordering")
    COUNTERS["reference_distributions"] += 1
    return dict(x=x, probabilities=probability, first_omitted_hit=hit[-1])


def reference_value(distribution, reward, eta):
    """Direct probabilities with centered MGF; independent analytic tail bound."""
    v, mu, sigma, b, t = distribution["x"]
    probability = distribution["probabilities"]
    r, eta = mp.mpf(reward), mp.mpf(eta)
    n0 = COUNT_TERMS+1
    D0 = n0*b-v-max(mu, mp.mpf(0))*t
    variance = sigma**2*t
    if D0 <= 0:
        raise ArithmeticError("reference tail geometry")
    ell = -eta*r
    positive_ell = max(ell, mp.mpf(0))
    log_rho = positive_ell-(b*D0+b*b/2)/variance
    if log_rho >= 0:
        raise ArithmeticError("reference tail ratio")
    rho = mp.exp(log_rho)
    denominator = -mp.expm1(log_rho)
    factor = n0/denominator+rho/(denominator**2)
    base_log = mp.log(2)+positive_ell*n0-D0**2/(2*variance)+mp.log(factor)
    if eta == 0:
        estimate = r*mp.fsum(n*probability[n] for n in range(1, COUNT_TERMS+1))
        log_bound = mp.log(abs(r))+base_log
    else:
        delta = mp.fsum(probability[n]*mp.expm1(ell*n)
                       for n in range(1, COUNT_TERMS+1))
        partial_mgf = 1+delta
        tail = mp.exp(mp.log(abs(ell))+base_log)
        if partial_mgf <= 0 or tail >= partial_mgf/2:
            raise ArithmeticError("reference centered MGF range")
        estimate = -mp.log1p(delta)/eta
        log_bound = mp.log(-mp.log1p(-tail/partial_mgf)/eta)
    COUNTERS["reference_value_evaluations"] += 1
    return estimate, log_bound


def scaled_identity(coefficients, gradient, bounds):
    terms = [a*b for a, b in zip(coefficients, gradient)]
    error = abs(math.fsum(terms))
    tail = math.fsum(abs(a)*b for a, b in zip(coefficients, bounds))
    arithmetic = 2e-11*(1+math.fsum(abs(x) for x in terms))
    return dict(residual=error, propagated_truncation_bound=tail,
                floating_allowance=arithmetic, passed=error <= tail+arithmetic)


def build_tables(x):
    base = tuple(mp.mpf(y) for y in x)
    tables = {"base": reference_distribution(base)}
    for j in range(5):
        for step in STEPS:
            h = mp.mpf(step)*(1+abs(base[j]))
            for sign in (-1, 1):
                changed = list(base)
                changed[j] += sign*h
                tables[(j, step, sign)] = reference_distribution(tuple(changed))
    return base, tables


def evaluate_cell(geometry_index, base, tables, reward, eta):
    x = GEOMETRIES[geometry_index]
    actual = count_ce_vjp(*x, reward, eta, tolerance=1e-10, value_tolerance=1e-13)
    reference, value_log_bound = reference_value(tables["base"], reward, eta)
    value_error = abs(mp.mpf(actual["value_result"]["estimate"])-reference)
    value_allowance = (mp.mpf(actual["value_result"]["truncation_gap_bound"])
                       +mp.mpf("2e-12")*(1+abs(reference)))
    gradient, bounds = actual["gradient"], actual["abs_truncation_bound"]
    checks = []
    directions = []
    for j in range(5):
        steps = []
        fd_values = []
        for step in STEPS:
            h = mp.mpf(step)*(1+abs(base[j]))
            plus, plus_log = reference_value(tables[(j, step, 1)], reward, eta)
            minus, minus_log = reference_value(tables[(j, step, -1)], reward, eta)
            fd = (plus-minus)/(2*h)
            log_error = mp.log(mp.exp(plus_log)+mp.exp(minus_log))-mp.log(2*h)
            truncation_ok = log_error < mp.log(mp.mpf("1e-40"))
            error = abs(mp.mpf(gradient[j])-fd)
            allowance = mp.mpf(bounds[j])+mp.mpf("2e-11")*(1+abs(fd))
            passed = bool(error <= allowance and truncation_ok)
            checks.append(passed)
            fd_values.append(fd)
            COUNTERS["finite_difference_comparisons"] += 1
            steps.append(dict(step=step, actual_h=mp.nstr(h, 90),
                              reference=mp.nstr(fd, 90), absolute_error=float(error),
                              arithmetic_allowance=float(mp.mpf("2e-11")*(1+abs(fd))),
                              derivative_truncation_bound=bounds[j],
                              reference_error_log_bound=float(log_error),
                              reference_error_below_1e_40=bool(truncation_ok), passed=passed))
        disagreement = abs(fd_values[0]-fd_values[1])
        agreement_limit = mp.mpf("1e-28")*(1+abs(fd_values[1]))
        agreement_passed = bool(disagreement <= agreement_limit)
        checks.append(agreement_passed)
        directions.append(dict(parameter=PARAMETERS[j], steps=steps,
                               fd_step_disagreement=mp.nstr(disagreement, 90),
                               fd_step_agreement_limit=mp.nstr(agreement_limit, 90),
                               fd_steps_agree=agreement_passed))
    v, mu, sigma, b, t = x
    space = scaled_identity((v, mu, sigma, b, 0.), gradient, bounds)
    temporal = scaled_identity((0., -mu, -.5*sigma, 0., t), gradient, bounds)
    signs = []
    for j, expected in ((0, 1), (1, 1), (3, -1), (4, 1)):
        allowance = bounds[j]+2e-11*(1+abs(gradient[j]))
        margin = expected*math.copysign(1., reward)*gradient[j]
        signs.append(dict(parameter=PARAMETERS[j], signed_margin=margin,
                          allowance=allowance, passed=margin >= -allowance))
    sigma_counterexample = None
    if geometry_index == 9 and reward > 0:
        sigma_counterexample = gradient[2] < 0 and all(
            mp.mpf(row["reference"]) < 0 for row in directions[2]["steps"])
        checks.append(bool(sigma_counterexample))
    checks.extend([bool(value_error <= value_allowance), space["passed"],
                   temporal["passed"], *(row["passed"] for row in signs)])
    return dict(geometry_index=geometry_index, parameters=dict(zip(PARAMETERS, x)),
                reward=reward, eta=eta, production=actual,
                reference_value=mp.nstr(reference, 90), value_error=float(value_error),
                value_allowance=float(value_allowance),
                reference_value_log_tail_bound=float(value_log_bound),
                directions=directions, space_scaling=space, time_scaling=temporal,
                signs=signs, sigma_negative_counterexample=sigma_counterexample,
                passed=all(checks))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    mp.mp.dps = MP_DIGITS
    rows, zeros, failure = [], [], None
    source_manifest = json.loads(Path(__file__).with_name("source_manifest.json").read_text())
    for row in source_manifest["files"]:
        raw = Path(__file__).with_name(row["name"]).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise RuntimeError("source binding mismatch: "+row["name"])
    base = dict(schema="frozen_reset_count_physical_law_vjp_v1",
                parameter_order=PARAMETERS, derivative_scope="fixed reward/eta; conditional law",
                source_bindings=source_manifest, precision=MP_DIGITS,
                reference_count_terms=COUNT_TERMS, finite_difference_steps=STEPS,
                floating_point_enclosure=False, pathwise_integer_AD=False,
                model_training=False, new_heldout=False,
                dependencies=dict(python=platform.python_version(), numpy=np.__version__,
                                  scipy=scipy.__version__, mpmath=mp.__version__))
    try:
        for gi, x in enumerate(GEOMETRIES):
            if time.monotonic()-started > 300:
                raise TimeoutError("scientific wall-time budget exhausted")
            point, tables = build_tables(x)
            for reward, eta in itertools.product(REWARDS, ETAS):
                if time.monotonic()-started > 300:
                    raise TimeoutError("scientific wall-time budget exhausted")
                rows.append(evaluate_cell(gi, point, tables, reward, eta))
                write_json(out/"partial.json", {**base, "complete": False,
                           "cells": rows, "zero_reward_cells": zeros,
                           "counters": COUNTERS})
        for eta in (0., 4.):
            result = count_ce_vjp(0., 0., .7, 1., 1., 0., eta)
            zeros.append(dict(eta=eta, result=result,
                              passed=result["gradient"] == [0.]*5
                              and result["abs_truncation_bound"] == [0.]*5
                              and result["exact_fixed_zero_reward"]))
    except Exception:
        failure = traceback.format_exc()
    elapsed = time.monotonic()-started
    cost = dict(wall_seconds=elapsed, cpu_seconds=time.process_time()-cpu_started,
                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                **COUNTERS,
                production_derivative_terms=sum(
                    row["production"]["derivative_terms"] for row in rows),
                production_value_terms=sum(
                    row["production"]["value_result"]["terms"] for row in rows),
                neural_linear_MAC=0, neural_training_steps=0, gpu_seconds=0.,
                scope="scalar special functions, high-precision CDFs, sums and differences")
    complete = failure is None and len(rows) == 80 and len(zeros) == 2
    count_gate = COUNTERS == dict(reference_hit_cdf_calls=27090,
                                 reference_distributions=210,
                                 reference_value_evaluations=1680,
                                 finite_difference_comparisons=800)
    passed = complete and count_gate and all(row["passed"] for row in rows+zeros)
    comparisons = [step for row in rows for direction in row["directions"]
                   for step in direction["steps"]]
    summary = dict(
        schema=base["schema"], complete=complete, passed=passed,
        cells_completed=len(rows), cells_expected=80,
        zero_reward_cells_completed=len(zeros), derivative_comparisons=len(comparisons),
        failed_cell_indices=[i for i, row in enumerate(rows) if not row["passed"]],
        count_gate=count_gate, cost=cost,
        max_derivative_absolute_error=max(
            (step["absolute_error"] for step in comparisons), default=None),
        max_value_absolute_error=max((row["value_error"] for row in rows), default=None),
        max_space_scaling_residual=max(
            (row["space_scaling"]["residual"] for row in rows), default=None),
        max_time_scaling_residual=max(
            (row["time_scaling"]["residual"] for row in rows), default=None),
        max_derivative_terms=max(
            (row["production"]["derivative_terms"] for row in rows), default=None),
        sigma_negative_examples=[
            dict(eta=row["eta"], gradient=row["production"]["gradient"][2],
                 passed=row["sigma_negative_counterexample"])
            for row in rows if row["sigma_negative_counterexample"] is not None],
        floating_point_enclosure=False, fixed_reward=True, fixed_eta=True,
        model_modified=False, trained=False, failure=failure)
    analysis = {**base, "complete": complete, "passed": passed,
                "cells": rows, "zero_reward_cells": zeros, "summary": summary}
    write_json(out/"partial.json", analysis)
    write_json(out/"analysis.json", analysis)
    write_json(out/"summary.json", summary)
    members = []
    for path in sorted(out.glob("*.json")):
        raw = path.read_bytes()
        members.append(dict(path=path.name, bytes=len(raw),
                            sha256=hashlib.sha256(raw).hexdigest()))
    write_json(out/"artifact-manifest.json", dict(
        schema="frozen_reset_law_vjp_artifacts_v1", members=members))
    print(json.dumps(summary, ensure_ascii=False, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
