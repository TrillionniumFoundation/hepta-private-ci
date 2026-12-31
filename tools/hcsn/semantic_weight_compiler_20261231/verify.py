"""Independent numerical qualification; recovery runs produce new evidence."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import platform
import shutil
import time

import mpmath as mp
import numpy as np

from .compiler import Compiler, CellSlot, InstalledCell, RejectedTarget, StaleState, SOURCE_PINS, DEFAULT_REPO


def density(t, distance, mu, sigma):
    if t == 0:
        return mp.mpf(0)
    return distance * mp.exp(-(distance + mu*t)**2 / (2*sigma*sigma*t)) / (sigma*mp.sqrt(2*mp.pi*t**3))


def integrate_density(x, mu, sigma, *, q=0, moment=0):
    return mp.quad(lambda t: t**moment * mp.exp(-q*t) * density(t, x, mu, sigma),
                   [0, mp.mpf(".1"), 1, 5, 20, 100, mp.inf])


def cdf_reference(x, mu, sigma, t):
    if t <= 0:
        return mp.mpf(0)
    z = sigma * mp.sqrt(2*t)
    return (mp.erfc((x+mu*t)/z) + mp.exp(-2*mu*x/(sigma*sigma))*mp.erfc((x-mu*t)/z))/2


def transform_reference(x, mu, sigma, q):
    return mp.exp(-x*(mu + mp.sqrt(mu*mu + 2*q*sigma*sigma))/(sigma*sigma))


def scalar(value):
    return mp.nstr(value, 85)


def independent_check(compiled, modules):
    x, mu, sigma, delay = [mp.mpf(float(v)) for v in compiled.weights]
    result = {"stored_weights": {k: float(v) for k, v in zip(("x", "mu", "sigma", "delay"), compiled.weights)},
              "f32_hex_bits": [f"{int(v):08x}" for v in compiled.weights.view("<u4")],
              "artifact_id": compiled.artifact_id, "checks": []}
    if compiled.spec["mode"] != "reset_moments":
        for target in compiled.spec["targets"]:
            q = mp.mpf(target["q"])
            integral = integrate_density(x, mu, sigma, q=q)
            closed = transform_reference(x, mu, sigma, q)
            difference = abs(integral-closed)
            assert difference < mp.mpf("1e-65"), "Independent density/Laplace disagreement"
            actual_error = abs(integral-mp.mpf(target["p"]))
            limit = mp.mpf(compiled.spec["budget"]["absolute"]) + mp.mpf(compiled.spec["budget"]["relative"]) * abs(mp.mpf(target["p"]))
            assert actual_error <= limit
            scaled = transform_reference(2*x, 2*mu, 2*sigma, q)
            assert abs(scaled-closed) < mp.mpf("1e-80")
            result["checks"].append({"kind": "Laplace_density_quadrature", "q": target["q"],
                                     "reference": scalar(integral), "quadrature_vs_formula_abs": scalar(difference),
                                     "stored_f32_target_abs_error": scalar(actual_error), "budget": scalar(limit),
                                     "fixed_distance_gauge_identity": "passed"})
    else:
        zeroth = integrate_density(x, mu, sigma)
        first = integrate_density(x, mu, sigma, moment=1)
        second = integrate_density(x, mu, sigma, moment=2)
        mean, variance = delay + first, second - first*first
        expected_mean, expected_var = delay - x/mu, -x*sigma*sigma/(mu**3)
        assert abs(zeroth-1) < mp.mpf("1e-65")
        assert max(abs(mean-expected_mean), abs(variance-expected_var)) < mp.mpf("1e-65")
        l = lambda q: transform_reference(x, mu, sigma, q)
        derivative_mean = delay - mp.diff(l, 0)
        derivative_var = mp.diff(l, 0, 2) - mp.diff(l, 0)**2
        assert max(abs(mean-derivative_mean), abs(variance-derivative_var)) < mp.mpf("1e-65")
        for key, value in (("mean", mean), ("variance", variance)):
            target = mp.mpf(compiled.spec["targets"][key])
            error = abs(value-target)
            limit = mp.mpf(compiled.spec["budget"]["absolute"]) + mp.mpf(compiled.spec["budget"]["relative"]) * abs(target)
            assert error <= limit
            result["checks"].append({"kind": "cycle_" + key + "_density_quadrature", "reference": scalar(value),
                                     "stored_f32_target_abs_error": scalar(error), "budget": scalar(limit)})
        result["checks"].append({"kind": "Laplace_derivative_moments", "status": "passed", "tolerance": "1e-65"})
    cell = InstalledCell(compiled, modules)
    horizon = 1.5
    output = cell.evaluate(cell.fresh_state(), horizon)
    assert output["status"] == "accepted"
    count = int(mp.floor(mp.mpf(horizon)/delay)) + 1 if delay else 64
    ref_m, ref_j = mp.mpf(0), mp.mpf(0)
    for n in range(1, count+1):
        t = mp.mpf(horizon) - (n-1)*delay
        if t > 0:
            ref_m += cdf_reference(n*x, mu, sigma, t)
            ref_j += density(t, n*x, mu, sigma)
    source_errors = {}
    for key, reference in (("m", ref_m), ("j", ref_j)):
        error = abs(mp.mpf(output["outputs"][key])-reference)
        bound = mp.mpf(output["absolute_error_upper"][key])
        assert error <= bound + mp.mpf("1e-65"), "Repository operator mismatch"
        source_errors[key] = {"actual_abs_error": scalar(error), "reported_upper": scalar(bound)}
    cdf_integral = mp.quad(lambda t: density(t, x, mu, sigma), [0, mp.mpf(".1"), mp.mpf(horizon)])
    assert abs(cdf_integral-cdf_reference(x, mu, sigma, mp.mpf(horizon))) < mp.mpf("1e-65")
    result["repository_evaluation"] = {
        "horizon_seconds": horizon, "status": output["status"],
        "m": output["outputs"]["m"], "j": output["outputs"]["j"],
        "all_output_error_upper_max": max(output["absolute_error_upper"].values()),
        "mean_and_flux_reference_errors": source_errors,
        "reference_sum_terms": count,
        "reference_note": "Finite exact sum with delay; 64-term high precision check without delay, not a new formal tail proof.",
    }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True, help="New result directory; existing paths are refused")
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--run-label", default="standalone_validation")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    mp.mp.dps = 90
    compiler = Compiler(repo_root=args.repo_root)
    cases = {
        "fixed_negative_drift": compiler.fixed_sigma_laplace(q=".2", p=".6", sigma=.75),
        "fixed_positive_drift": compiler.fixed_sigma_laplace(q=".1", p=".4", sigma=.75),
        "fixed_zero_drift": compiler.fixed_sigma_laplace(q=".5", p=mp.nstr(mp.exp(-1), 90), sigma=1.),
        "two_laplace_targets": compiler.pair_laplace(q1=".1", p1=".65", q2=".5", p2=".3"),
        "reset_rounded_parameters": compiler.reset_moments(mean="3.25", variance="18", delay=.25),
        "reset_exact_parameters": compiler.reset_moments(mean="2.25", variance="4.5", delay=.25),
    }
    results = []
    for name, compiled in cases.items():
        destination = compiler.write_bundle(compiled, args.output/name)
        loaded = compiler.load_bundle(destination)
        assert np.array_equal(loaded.weights.view("<u4"), compiled.weights.view("<u4"))
        row = independent_check(loaded, compiler.modules)
        row.update({"name": name, "bundle": str(destination), "post_load_interval_checks": loaded.checks})
        results.append(row)
    invalid = {
        "bool_distance": lambda: Compiler(x=True, repo_root=args.repo_root),
        "unfixed_time_unit": lambda: Compiler(time_unit="ms", repo_root=args.repo_root),
        "nonrepresentable_fixed_distance": lambda: Compiler(x=".1", repo_root=args.repo_root),
        "probability_one": lambda: compiler.fixed_sigma_laplace(q=1, p=1, sigma=.75),
        "probability_zero": lambda: compiler.fixed_sigma_laplace(q=1, p=0, sigma=.75),
        "nonpositive_q": lambda: compiler.fixed_sigma_laplace(q=0, p=".5", sigma=.75),
        "nonfinite_p": lambda: compiler.fixed_sigma_laplace(q=1, p="NaN", sigma=.75),
        "nonrepresentable_fixed_sigma": lambda: compiler.fixed_sigma_laplace(q=".1", p=".5", sigma=".8"),
        "duplicate_q": lambda: compiler.pair_laplace(q1=".1", p1=".6", q2=".1", p2=".3"),
        "duplicate_kappa": lambda: compiler.pair_laplace(q1=".1", p1=".6", q2=".2", p2=".6"),
        "near_degenerate_pair": lambda: compiler.pair_laplace(q1=".1", p1=".6", q2=".1000000000001", p2=".5999999999999"),
        "negative_diffusion_variance": lambda: compiler.pair_laplace(q1=".1", p1=".6", q2=".2", p2=".3"),
        "mean_not_above_delay": lambda: compiler.reset_moments(mean=".25", variance=1, delay=.25),
        "zero_variance": lambda: compiler.reset_moments(mean=3, variance=0, delay=.25),
        "drift_outside_frozen_domain": lambda: compiler.fixed_sigma_laplace(q=2, p=".6", sigma=.75),
        "diffusion_outside_frozen_domain": lambda: compiler.fixed_sigma_laplace(q=".1", p=".5", sigma=.5),
        "delay_outside_frozen_domain": lambda: compiler.reset_moments(mean="2.0625", variance="4.5", delay=.0625),
        "f32_budget_failure": lambda: Compiler(absolute_budget="1e-15", relative_budget=0, repo_root=args.repo_root).fixed_sigma_laplace(q=".2", p=".6", sigma=.75),
    }
    rejects = []
    for name, call in invalid.items():
        try:
            call()
        except RejectedTarget as error:
            rejects.append({"name": name, "status": "rejected", "reason": str(error)})
        else:
            raise AssertionError("Invalid target accepted: " + name)
    slot = CellSlot(compiler)
    old = slot.activate(args.output/"fixed_negative_drift")
    original_id = slot.current.compiled.artifact_id
    corrupted = args.output/"corrupted_candidate"
    shutil.copytree(args.output/"fixed_positive_drift", corrupted)
    data = bytearray((corrupted/"weights.npz").read_bytes())
    data[-1] ^= 1
    (corrupted/"weights.npz").write_bytes(data)
    try:
        slot.activate(corrupted)
    except RejectedTarget:
        assert slot.current.compiled.artifact_id == original_id
    else:
        raise AssertionError("Corrupted candidate accepted")
    shutil.rmtree(corrupted)
    current = slot.activate(args.output/"fixed_positive_drift")
    try:
        slot.current.evaluate(old, 1.)
    except StaleState:
        pass
    else:
        raise AssertionError("Old state survived a weight change")
    restored = slot.rollback()
    assert slot.current.compiled.artifact_id == original_id
    for invalid_state in (old, current, replace(restored, elapsed_seconds=1.)):
        try:
            slot.current.evaluate(invalid_state, 1.)
        except StaleState:
            pass
        else:
            raise AssertionError("Rollback or carried state bypassed fresh origin requirement")
    assert slot.current.evaluate(restored, 1.)["status"] == "accepted"
    assert slot.current.evaluate(restored, 0.)["outputs"]["m"] == 0
    refractory = InstalledCell(cases["reset_exact_parameters"], compiler.modules)
    assert refractory.evaluate(refractory.fresh_state(), 0.)["outputs"]["m"] == 0
    report = {
        "status": "passed", "run_label": args.run_label,
        "qualification_panel_id": "analytic_first_passage_six_cases_v1",
        "panel_repetitions_are_independent_samples": False,
        "scope": "Analytic Brownian first-passage/reset parameter compiler; not a foundation model or end-to-end training.",
        "accepted_cases": len(results), "rejected_target_cases": len(rejects),
        "f32_roundtrip_cases": len(results), "independent_reference_decimal_digits": 90,
        "quadrature_vs_formula_tolerance": "1e-65", "interval_admission_decimal_digits": 100,
        "data_fitting_steps": 0, "backpropagation_steps": 0, "gpu_calls": 0,
        "runtime_state_checks": {"failed_candidate_keeps_previous": "passed", "old_state_after_edit": "rejected",
                                 "old_state_after_rollback": "rejected", "carried_elapsed_state": "rejected",
                                 "fresh_rollback_state": "accepted", "zero_horizon_both_operators": "passed"},
        "sources": {k: {"path": v[0], "sha256": v[1]} for k, v in SOURCE_PINS.items()},
        "repo_root_used": str(args.repo_root),
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__},
        "cases": results, "rejections": rejects, "elapsed_seconds": time.perf_counter()-started,
    }
    (args.output/"results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ("status", "run_label", "accepted_cases", "rejected_target_cases", "f32_roundtrip_cases", "elapsed_seconds")}, indent=2))


if __name__ == "__main__":
    main()
