#!/usr/bin/env python3
"""Prospective density/renewal-transform and independent count-law checks."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import resource
import time
import traceback
import warnings
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import IntegrationWarning, quad

import renewal_reference as ref


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def run(output, protocol):
    started = time.perf_counter()
    out = Path(output)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Output must be new")
    out.mkdir(parents=True, exist_ok=True)
    report = dict(schema="frozen-renewal-reference-v1", complete=False,
                  source_sha256=sha(__file__), reference_sha256=sha(ref.__file__),
                  protocol_sha256=sha(protocol), python=platform.python_version(),
                  numpy=np.__version__, scipy=scipy.__version__, model_calls=0,
                  training_steps=0, rows=[], laplace_rows=[], sampling_rows=[],
                  failures=[], warnings=[], work={"density_calls": 0,
                  "killed_density_calls": 0, "laplace_calls": 0})
    arrays = {}
    def guard():
        if time.perf_counter() - started > 120:
            raise TimeoutError("120-second prospective science cap")
    def check(label, a, b, tolerance, case):
        if not math.isfinite(a) or not math.isfinite(b) or abs(a - b) > tolerance:
            report["failures"].append(dict(label=label, case=case, left=a,
                right=b, error=abs(a - b), tolerance=tolerance))
    def density_cdf(d, mu, sigma, t):
        def density(u):
            report["work"]["density_calls"] += 1
            if u <= 0:
                return 0.0
            logvalue = math.log(d / (sigma * math.sqrt(2 * math.pi))) - 1.5 * math.log(u)
            logvalue -= (d - mu * u)**2 / (2 * sigma * sigma * u)
            return math.exp(logvalue)
        mode = 2 * d * d / (3 * sigma * sigma + math.sqrt(9 * sigma**4 + 4 * mu * mu * d * d))
        points = [mode] if 0 < mode < t else None
        return quad(density, 0, t, epsabs=2e-12, epsrel=2e-11, limit=200, points=points)
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", IntegrationWarning)
            for case, (mu, sigma, b, fraction, t) in enumerate(itertools.product(
                    (-1., 0., 1., 3.), (.35, .7, 1.2), (.5, 1., 2.), (-.5, 0., .5), (.1, .5, 2.))):
                guard()
                v = fraction * b
                d = b - v
                result = ref.renewal_mean(v, mu, sigma, b, t)
                independent = [density_cdf(d + n * b, mu, sigma, t) for n in range(result.terms + 20)]
                independent_mean = math.fsum(x[0] for x in independent)
                analytic = [ref.first_passage(d + n * b, mu, sigma, t)[0] for n in range(len(independent))]
                maximum_cdf_error = max(abs(a - q[0]) for a, q in zip(analytic, independent))
                check("first_passage_density", maximum_cdf_error, 0., 3e-10, case)
                check("count_mean_density", result.count_mean_partial, independent_mean, 5e-9, case)
                omitted = math.fsum(analytic[result.terms:])
                if omitted > result.count_tail_bound + 3e-14:
                    report["failures"].append(dict(label="analytic_tail", case=case,
                        omitted=omitted, bound=result.count_tail_bound))
                variance = sigma * sigma * t
                m = v + mu * t
                def killed(x):
                    report["work"]["killed_density_calls"] += 1
                    return math.exp(-.5 * (x - m)**2 / variance) / math.sqrt(2 * math.pi * variance) * -math.expm1(2 * d * (x - b) / variance)
                mass, mass_error = quad(killed, -math.inf, b, epsabs=2e-10, epsrel=2e-11, limit=200)
                moment, moment_error = quad(lambda x: x * killed(x), -math.inf, b, epsabs=2e-10, epsrel=2e-11, limit=200)
                check("killed_mass", mass, ref.first_passage(d, mu, sigma, t)[1], 3e-10, case)
                check("old_mean_is_killed_moment", moment, result.interval_end_reset_mean,
                      3e-10 + 1e-10 * abs(moment), case)
                cdf = np.asarray([q[0] for q in independent])
                count_probabilities = np.concatenate(([1 - cdf[0]], cdf[:-1] - cdf[1:]))
                ce_rows = []
                for eta in (0., 1., 4.):
                    ce = ref.count_certainty_equivalent(v, mu, sigma, b, t, .1, eta)
                    if eta == 0:
                        ce_independent = .1 * independent_mean
                    else:
                        pgf = math.fsum(float(p) * math.exp(-eta * .1 * n)
                                        for n, p in enumerate(count_probabilities))
                        ce_independent = -math.log(pgf) / eta
                    check("count_reward_ce", ce["lower"], ce_independent, 5e-9, (case, eta))
                    ce_rows.append(dict(eta=eta, series=ce, density_reference=ce_independent))
                report["rows"].append(dict(case=case, voltage=v, drift=mu, sigma=sigma,
                    barrier=b, time=t, series=result.as_dict(), independent_count_mean=independent_mean,
                    max_density_cdf_error=maximum_cdf_error,
                    max_density_quadrature_error=max(q[1] for q in independent),
                    omitted_next20=omitted, killed_mass=mass, killed_mass_quad_error=mass_error,
                    killed_moment=moment, killed_moment_quad_error=moment_error,
                    instantaneous_minus_interval_end=result.terminal_mean_partial-result.interval_end_reset_mean,
                    count_ce=ce_rows))
                if (case + 1) % 27 == 0:
                    save(out / "partial.json", report)
            for case, (mu, discount) in enumerate(itertools.product((-1., 0., 1.), (.25, 1., 3.))):
                guard()
                def transform(t):
                    report["work"]["laplace_calls"] += 1
                    guard()
                    return math.exp(-discount * t) * ref.renewal_mean(.2, mu, .7, 1., t).count_mean_partial
                actual, quad_error = quad(transform, 0, math.inf, epsabs=2e-9, epsrel=2e-9, limit=200)
                expected = ref.count_mean_laplace(.2, mu, .7, 1., discount)
                check("laplace_renewal", actual, expected, 2e-8 + 2e-9 * abs(expected), case)
                report["laplace_rows"].append(dict(case=case, drift=mu, discount=discount,
                    integrated=actual, closed=expected, error=abs(actual-expected), quad_error=quad_error))
            for case, (mu, b, t) in enumerate(itertools.product((-1., 0., 1., 3.), (.5, 1.), (.5, 2.))):
                guard()
                counts = ref.sample_count(50000, 983001 + case, 0., mu, .7, b, t)
                expected = ref.renewal_mean(0., mu, .7, b, t)
                mean = float(counts.mean())
                se = float(counts.std(ddof=1) / math.sqrt(len(counts)))
                difference = mean - expected.count_mean_partial
                arrays[f"case{case}__counts"] = counts
                report["sampling_rows"].append(dict(case=case, seed=983001+case,
                    paths=len(counts), voltage=0., drift=mu, sigma=.7, barrier=b, time=t,
                    mean=mean, standard_error=se, series_mean=expected.count_mean_partial,
                    difference=difference, standardized_difference=difference/se if se else None,
                    histogram=np.bincount(counts).tolist(), statistical_gate=False))
            report["warnings"] = [str(w.message) for w in caught]
        zero = ref.renewal_mean(-.2, 1., .7, 1., 0.)
        check("zero_time_count", zero.count_mean_partial, 0., 0., "zero")
        check("zero_time_voltage", zero.terminal_mean_partial, -.2, 0., "zero")
        center = ref.first_passage(1., 0., 1., 1.)[0]
        mixture = .5 * (ref.first_passage(.5, 0., 1., 1.)[0] + ref.first_passage(1.5, 0., 1., 1.)[0])
        if not mixture > center:
            raise AssertionError("Equal-mean counterexample")
        report["mean_closure_counterexample"] = dict(center_hit=center, mixture_hit=mixture,
                                                       mixture_minus_center=mixture-center)
        invalid = [(lambda: ref.renewal_mean(1., 0., 1., 1., 1.)),
                   (lambda: ref.renewal_mean(0., 0., 0., 1., 1.)),
                   (lambda: ref.renewal_mean(-1., 0., 1., 0., 1.)),
                   (lambda: ref.renewal_mean(0., 0., 1., 1., -1.)),
                   (lambda: ref.count_certainty_equivalent(0., 0., 1., 1., 1., -.1, 1.)),
                   (lambda: ref.count_certainty_equivalent(0., 0., 1., 1., 1., .1, -1.))]
        for i, fn in enumerate(invalid):
            try:
                fn()
            except ValueError:
                continue
            raise AssertionError("Invalid input accepted: " + str(i))
        report["invalid_inputs_rejected"] = len(invalid)
        if (len(report["rows"]), len(report["laplace_rows"]), len(report["sampling_rows"])) != (324, 9, 16):
            raise AssertionError("Incomplete predeclared grid")
        report["complete"] = not report["failures"]
    except Exception:
        report["failures"].append(dict(traceback=traceback.format_exc()))
    report["seconds"] = time.perf_counter() - started
    usage = resource.getrusage(resource.RUSAGE_SELF)
    report.update(process_cpu_seconds=usage.ru_utime+usage.ru_stime, peak_rss_bytes=usage.ru_maxrss*1024)
    np.savez_compressed(out / "counts.npz", **arrays)
    save(out / "analysis.json", report)
    summary = {k:v for k,v in report.items() if k not in ("rows", "laplace_rows", "sampling_rows")}
    summary.update(cases=len(report["rows"]), laplace_cases=len(report["laplace_rows"]),
                   sampling_cases=len(report["sampling_rows"]))
    if report["rows"]:
        summary.update(max_cdf_error=max(r["max_density_cdf_error"] for r in report["rows"]),
            max_count_mean_error=max(abs(r["series"]["count_mean_partial"]-r["independent_count_mean"]) for r in report["rows"]),
            max_frozen_mean_difference=max(abs(r["instantaneous_minus_interval_end"]) for r in report["rows"]))
    if report["laplace_rows"]:
        summary["max_laplace_error"] = max(r["error"] for r in report["laplace_rows"])
    if report["sampling_rows"]:
        summary["max_abs_sampling_z"] = max(abs(r["standardized_difference"]) for r in report["sampling_rows"] if r["standardized_difference"] is not None)
    save(out / "summary.json", summary)
    files = [dict(path=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file()]
    save(out / "artifact-manifest.json", dict(schema="frozen-renewal-manifest-v1", complete=report["complete"], files=files))
    print(json.dumps(summary, allow_nan=False), flush=True)
    return 0 if report["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--protocol", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.protocol))
