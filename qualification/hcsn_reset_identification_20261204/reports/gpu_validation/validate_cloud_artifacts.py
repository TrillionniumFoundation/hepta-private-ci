"""Independent frozen replay of reset-law CUDA experiment artifacts.

No production module, optimizer, latent reset, or uncensored time is imported.
The inverse-Gaussian event/survival implementation is scipy.stats.invgauss.
True weights are used only for checking prespecified post-fit scoring fields.
"""

import argparse
import hashlib
import itertools
import json
import math
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
from scipy.special import logsumexp
from scipy.stats import invgauss


SEEDS = (65101, 65107, 65111)
COUNTS = (2048, 8192)
METHOD_CAPS = {"analytic_newton": 200, "mixture_em": 10000,
               "autograd_lbfgs": 300, "autograd_adam": 4000}
EXPECTED_PANELS = set(itertools.product(COUNTS, SEEDS))
EXPECTED_RUNS = {(n, s, m) for n, s in EXPECTED_PANELS for m in METHOD_CAPS}
SUPPORT = np.array([.25, .65, 1.3])
SCORING_ONLY_TRUTH = np.array([.25, .5, .25])
REFRACTORY, SIGMA, GAP_TOL = .12, .6, 1e-8
PARITY_TOL, SCORE_TOL, SIMPLEX_TOL = 1e-10, 1e-10, 1e-10
GAP_FLOOR = -1e-11
THRESHOLDS = {str(x): x for x in (1e-4, 1e-6, GAP_TOL)}
SOURCE_HASHES = {
    "reset_mixture.py": "a8f938f6ad0655b556a94b82a5fab4bea57230c127ed23be6ff8afa8e962ec12",
    "gpu_experiment.py": "f2e5b496a8393170309cc838545c66b869ce146acf699278532a6351e8a2f250",
    "PROTOCOL.md": "85118af7e1e912b03504084731704594cf44e81c4471d84e3e2f9985da61c645",
}
LIMITATIONS = [
    "The two support-misspecification controls lack original observed arrays and full traces; their numerical claims cannot be independently replayed from this archive.",
    "Elapsed times and GPU identity are runtime records, not independent hardware attestation or repeated timing measurements.",
    "Intermediate threshold times are checked against sparse traces; all per-iteration weights are not archived, so intermediate first crossings cannot be independently reconstructed.",
    "Only paired independently qualified CUDA candidates enter speed ratios; failures have no invented time-to-quality. CPU SLSQP is a separate CPU reference.",
    "Kernel construction, transfers, startup, warmup, export, CPU reference and remote lifecycle costs are not silently included in an inner-solver speed ratio.",
    "The independent floating-point gap replay is not an outward-rounded certificate. This is a known-kernel three-weight synthetic identification study, not hidden-encoder or entire-network training.",
]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def valid_simplex(weights, size=3):
    try:
        w = np.asarray(weights, dtype=np.float64)
    except (TypeError, ValueError):
        return False
    return bool(w.shape == (size,) and np.isfinite(w).all() and (w >= 0).all()
                and abs(float(w.sum()) - 1.) <= SIMPLEX_TOL)


def independent_log_kernel(times, events, speeds, support=SUPPORT):
    """IG mean r/v and shape r**2/sigma**2; scipy mu = mean/shape."""
    times, speeds = np.asarray(times), np.asarray(speeds)
    raw_events = np.asarray(events)
    if (times.ndim != 1 or speeds.shape != times.shape or raw_events.shape != times.shape
            or len(times) == 0 or not np.isfinite(times).all() or not np.isfinite(speeds).all()
            or raw_events.dtype.kind not in "biuf" or not np.isfinite(raw_events).all()
            or not np.isin(raw_events, [0, 1]).all() or (times < 0).any() or (speeds <= 0).any()):
        raise ValueError("invalid independent observed interval inputs")
    support = np.asarray(support, dtype=np.float64)
    if support.ndim != 1 or not np.isfinite(support).all() or (support <= 0).any():
        raise ValueError("invalid reset support")
    events = raw_events.astype(bool)
    active = times - REFRACTORY
    if (events & (active <= 0)).any():
        raise ValueError("event in refractory period")
    scale = support[None, :] ** 2 / SIGMA ** 2
    mu = SIGMA ** 2 / (speeds[:, None] * support[None, :])
    out = np.zeros((len(times), len(support)), dtype=np.float64)
    out[events] = invgauss.logpdf(active[events, None], mu[events], scale=scale)
    censor = ~events & (active > 0)
    out[censor] = invgauss.logsf(active[censor, None], mu[censor], scale=scale)
    if not np.isfinite(out).all():
        raise FloatingPointError("nonfinite independent inverse-Gaussian kernel")
    return out


def replay(log_kernel, weights):
    if not valid_simplex(weights, log_kernel.shape[1]):
        raise ValueError("candidate is not a finite probability simplex vector")
    w = np.asarray(weights, dtype=np.float64)
    offset = np.max(log_kernel, axis=1)
    a = np.exp(log_kernel - offset[:, None])
    mixture = np.sum(a * w[None, :], axis=1)
    if (mixture <= 0).any() or not np.isfinite(mixture).all():
        raise FloatingPointError("zero or nonfinite mixture probability")
    component_scores = np.mean(a / mixture[:, None], axis=0)
    scaled = float(np.mean(-np.log(mixture)))
    logw = np.full(w.shape, -np.inf)
    np.log(w, out=logw, where=w > 0)
    nll = float(-np.mean(logsumexp(log_kernel + logw[None, :], axis=1)))
    return {"objective_scaled": scaled, "nll": nll,
            "gap": float(np.max(component_scores) - 1.),
            "gradient": (-component_scores).tolist(),
            "score_conservation_error": abs(float(component_scores @ w) - 1.),
            "nll_scaling_identity_error": abs(nll - (scaled - float(offset.mean())))}


class Audit:
    def __init__(self):
        self.checks = []

    def check(self, name, condition, detail=None):
        item = {"name": name, "pass": bool(condition)}
        if detail is not None:
            item["detail"] = detail
        self.checks.append(item)
        return bool(condition)

    def close(self, name, a, b, tolerance=PARITY_TOL):
        good = finite_number(a) and finite_number(b)
        difference = abs(float(a) - float(b)) if good else None
        return self.check(name, good and difference <= tolerance,
                          {"absolute_error": difference, "tolerance": tolerance})

    def duration(self, name, value):
        return self.check(name, finite_number(value) and value >= 0)


def read_strict_json(path):
    def nonfinite(value):
        raise ValueError("nonfinite JSON number: " + value)
    def unique_pairs(pairs):
        output = {}
        for key, value in pairs:
            if key in output:
                raise ValueError("duplicate JSON field: " + key)
            output[key] = value
        return output
    return json.loads(Path(path).read_text(), parse_constant=nonfinite,
                      object_pairs_hook=unique_pairs)


def check_fit_record(audit, run, label, cap, initial=None):
    method = run["method"]
    audit.check(label + ".simplex", valid_simplex(run.get("weights")))
    steps = run.get("steps")
    legal_steps = isinstance(steps, int) and not isinstance(steps, bool) and 0 <= steps <= cap
    audit.check(label + ".steps_cap", legal_steps and run.get("cap") == cap)
    for name in ("fit_wall_seconds", "weight_export_seconds"):
        audit.duration(label + "." + name, run.get(name))
    for name in ("objective_scaled", "gap"):
        audit.check(label + ".finite_" + name, finite_number(run.get(name)))
    audit.check(label + ".registered_stopping_cause", legal_steps
                and (steps == cap or (finite_number(run.get("gap")) and run["gap"] <= GAP_TOL)))
    calls = run.get("gradient_backward_calls")
    legal_calls = isinstance(calls, int) and not isinstance(calls, bool) and calls >= 0
    if legal_steps and legal_calls:
        legal_calls = (calls == 0 if method in ("analytic_newton", "mixture_em") else
                       calls == steps if method == "autograd_adam" else calls >= steps)
    audit.check(label + ".backward_call_accounting", legal_calls)
    trace = np.asarray(run.get("trace"), dtype=np.float64)
    trace_ok = (trace.ndim == 2 and trace.shape[1] == 4 and len(trace) > 0
                and np.isfinite(trace).all() and legal_steps)
    if not audit.check(label + ".trace_shape_finite", trace_ok):
        return
    indices = sorted(set(range(0, steps + 1, 5)) | {steps})
    audit.check(label + ".trace_indices", trace[:, 0].tolist() == indices)
    audit.check(label + ".trace_clock_order", bool((np.diff(trace[:, 3]) >= 0).all())
                and trace[0, 3] >= 0 and trace[-1, 3] <= run["fit_wall_seconds"] + 1e-6)
    audit.close(label + ".final_trace_loss", float(trace[-1, 1]), run["objective_scaled"], 1e-13)
    audit.close(label + ".final_trace_gap", float(trace[-1, 2]), run["gap"], 1e-13)
    audit.check(label + ".trace_gap_nonnegative", bool((trace[:, 2] >= -1e-10).all()))
    if method in ("analytic_newton", "mixture_em"):
        audit.check(label + ".descent_trace", bool((np.diff(trace[:, 1]) <= 1e-11).all()))
    if initial is not None:
        audit.close(label + ".uniform_initial_loss", float(trace[0, 1]), initial["objective_scaled"])
        audit.close(label + ".uniform_initial_gap", float(trace[0, 2]), initial["gap"])
    times = run.get("threshold_seconds", {})
    audit.check(label + ".known_thresholds", isinstance(times, dict) and set(times) <= set(THRESHOLDS))
    for key, threshold in THRESHOLDS.items():
        qualifies_final = run["gap"] <= threshold
        audit.check(label + ".threshold_final_consistency_" + key,
                    not qualifies_final or key in times)
        if key not in times:
            audit.check(label + ".threshold_absent_trace_" + key,
                        not bool((trace[:, 2] <= threshold).any()))
            continue
        crossing = times[key]
        valid_time = finite_number(crossing) and 0 <= crossing <= run["fit_wall_seconds"] + 1e-6
        audit.check(label + ".threshold_time_" + key, valid_time)
        if valid_time:
            earlier = trace[:, 3] < crossing - 1e-12
            qualified = trace[:, 2] <= threshold
            audit.check(label + ".threshold_trace_consistency_" + key,
                        not bool((earlier & qualified).any()))
    ordered = [times[key] for key in THRESHOLDS if key in times]
    audit.check(label + ".threshold_order", all(a <= b for a, b in zip(ordered, ordered[1:])))
    if str(GAP_TOL) in times:
        audit.check(label + ".terminal_threshold_is_final", run["gap"] <= GAP_TOL)
        audit.close(label + ".terminal_crossing_trace_time", times[str(GAP_TOL)],
                    float(trace[-1, 3]), 1e-12)


def validate(result_path, observations_path, source_dir=None):
    audit = Audit()
    report = {"validator_sha256": sha256(__file__),
              "plan_sha256": sha256(Path(__file__).with_name("VALIDATION_PLAN.md")),
              "validation_started_utc": datetime.now(timezone.utc).isoformat(),
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "scipy": scipy.__version__},
              "no_optimization_performed": True, "production_module_imported": False,
              "limitations": LIMITATIONS, "checks": audit.checks, "candidate_replays": [],
              "cpu_reference_replays": [], "paired_cuda_timing": {}}
    try:
        report["input_hashes"] = {"result.json": sha256(result_path),
                                  "observations.npz": sha256(observations_path)}
        result = read_strict_json(result_path)
        audit.check("experiment_kind", result.get("kind") == "synthetic observed-reset identification; no encoder training")
        audit.check("source_sha_exact", result.get("source_hashes") == SOURCE_HASHES)
        if source_dir is not None:
            for name, expected in SOURCE_HASHES.items():
                audit.check("local_source_sha_" + name, sha256(Path(source_dir) / name) == expected)
        audit.check("observation_sha_exact", result.get("observations_sha256") == report["input_hashes"]["observations.npz"])
        protocol = result["protocol"]
        audit.check("protocol_exact", protocol == {"seeds": list(SEEDS), "counts": list(COUNTS),
                    "gap_tolerance": GAP_TOL, "support": SUPPORT.tolist(),
                    "truth": SCORING_ONLY_TRUTH.tolist(), "device_dtype": "CUDA float64", "refractory": REFRACTORY})
        environment = result["environment"]
        audit.check("declared_cuda_device", isinstance(environment.get("gpu"), str) and bool(environment["gpu"])
                    and isinstance(environment.get("cuda"), str) and bool(environment["cuda"])
                    and isinstance(environment.get("device_count"), int) and environment["device_count"] >= 1)
        audit.check("cuda_arithmetic_probe", result.get("gpu_probe_sum") == sum(i*i for i in range(4096)))
        for name in ("import_seconds", "gpu_init_seconds", "warmup_seconds", "total_entry_wall_seconds_through_archive"):
            audit.duration(name, result.get(name))
        raw_runs, raw_panels = result["runs"], result["panels"]
        run_keys = [(r.get("count"), r.get("seed"), r.get("method")) for r in raw_runs]
        panel_keys = [(p.get("count"), p.get("seed")) for p in raw_panels]
        audit.check("exact_24_runs_no_duplicate", len(run_keys) == 24 and len(set(run_keys)) == 24 and set(run_keys) == EXPECTED_RUNS)
        audit.check("exact_6_panels_no_duplicate", len(panel_keys) == 6 and len(set(panel_keys)) == 6 and set(panel_keys) == EXPECTED_PANELS)
        if set(run_keys) != EXPECTED_RUNS or set(panel_keys) != EXPECTED_PANELS:
            raise ValueError("incomplete or unknown panel/method cohort")
        runs = {key: run for key, run in zip(run_keys, raw_runs)}
        panels = {key: panel for key, panel in zip(panel_keys, raw_panels)}
        warmup = result["warmup_results"]
        audit.check("warmup_exact_four_methods", [r["method"] for r in warmup] == list(METHOD_CAPS))
        warm_kernel = np.log(np.array([[.2, .5, 1.], [1., .4, .1], [.4, 1., .7]]))
        warm_initial = replay(warm_kernel, np.ones(3)/3)
        for run in warmup:
            name = "warmup." + run["method"]
            check_fit_record(audit, run, name, 12, warm_initial)
            checked = replay(warm_kernel, run["weights"])
            audit.close(name + ".loss_replay", checked["objective_scaled"], run["objective_scaled"])
            audit.close(name + ".gap_replay", checked["gap"], run["gap"])
            audit.check(name + ".quality_flag", isinstance(run["quality_pass"], bool)
                        and run["quality_pass"] == (run["gap"] <= GAP_TOL))
        expected_arrays = {f"n{n}_s{s}_{split}_{field}" for n, s in EXPECTED_PANELS
                           for split in ("train", "held") for field in ("times", "events", "speeds")}
        candidate_by_key = {}
        panel_replays = {}
        with np.load(observations_path, allow_pickle=False) as archive:
            if not audit.check("exact_36_observed_arrays_no_latents", len(archive.files) == 36 and set(archive.files) == expected_arrays):
                raise ValueError("archive schema does not match frozen observation-only archive")
            for count, seed in sorted(EXPECTED_PANELS):
                label, panel = f"n{count}_s{seed}", panels[(count, seed)]
                kernels = {}
                for split, size in (("train", count), ("held", 4096)):
                    values = {field: archive[f"{label}_{split}_{field}"] for field in ("times", "events", "speeds")}
                    audit.check(label + "." + split + ".shapes", all(v.shape == (size,) for v in values.values()))
                    t, e, v = values["times"], values["events"], values["speeds"]
                    audit.check(label + "." + split + ".event_dtype", e.dtype == np.dtype(bool))
                    audit.check(label + "." + split + ".design_domain", bool(np.isfinite(t).all())
                                and bool(np.isfinite(v).all()) and bool(np.isin(v, [.8, 1.4]).all())
                                and bool((t > REFRACTORY).all()) and bool((t <= 3.5).all())
                                and bool((t[~e] >= .25).all()))
                    kernels[split] = independent_log_kernel(t, e, v)
                    if split == "train":
                        audit.close(label + ".censor_fraction", panel["censor_fraction"], float((~e).mean()), 1e-15)
                initial = replay(kernels["train"], np.ones(3) / 3)
                order = np.random.default_rng(seed + count).permutation(list(METHOD_CAPS)).tolist()
                audit.check(label + ".registered_method_order", panel["order"] == order)
                actual_order = [r["method"] for r in raw_runs if r["count"] == count and r["seed"] == seed]
                audit.check(label + ".recorded_run_order", actual_order == order)
                for name in ("prep_seconds", "host_to_cuda_seconds", "cpu_slsqp_seconds"):
                    audit.duration(label + "." + name, panel[name])
                grad_error = panel["analytic_autograd_gradient_max_error"]
                audit.check(label + ".recorded_gradient_check", finite_number(grad_error) and 0 <= grad_error <= 1e-11)
                for name, weights in (("truth", SCORING_ONLY_TRUTH), ("uniform", np.ones(3)/3)):
                    audit.close(label + "." + name + "_held_nll", panel[name + "_held_nll"], replay(kernels["held"], weights)["nll"], SCORE_TOL)
                current = []
                for method in METHOD_CAPS:
                    key, name = (count, seed, method), label + "." + method
                    run = runs[key]
                    check_fit_record(audit, run, name, METHOD_CAPS[method], initial)
                    train, held = replay(kernels["train"], run["weights"]), replay(kernels["held"], run["weights"])
                    audit.close(name + ".scaled_loss_replay", train["objective_scaled"], run["objective_scaled"])
                    audit.close(name + ".cuda_gap_replay", train["gap"], run["gap"])
                    audit.close(name + ".production_cpu_gap_replay", train["gap"], run["cpu_recomputed_gap"])
                    audit.close(name + ".train_nll_replay", train["nll"], run["train_nll"], SCORE_TOL)
                    audit.close(name + ".held_nll_replay", held["nll"], run["held_nll"], SCORE_TOL)
                    audit.check(name + ".gap_lower_bound", train["gap"] >= GAP_FLOOR)
                    audit.check(name + ".score_conservation", train["score_conservation_error"] <= 1e-12)
                    audit.check(name + ".row_scaling_identity", train["nll_scaling_identity_error"] <= 1e-12)
                    audit.close(name + ".postfit_truth_tv", run["weight_tv_from_truth"],
                                float(np.abs(np.asarray(run["weights"]) - SCORING_ONLY_TRUTH).sum()/2), 1e-13)
                    declared_parity = (abs(train["objective_scaled"] - run["objective_scaled"]) <= PARITY_TOL
                                       and abs(run["cpu_recomputed_gap"] - run["gap"]) <= PARITY_TOL
                                       and run["cpu_recomputed_gap"] >= GAP_FLOOR)
                    gpu_pass = run["gap"] <= GAP_TOL
                    production_cpu_pass = run["cpu_recomputed_gap"] <= GAP_TOL
                    declared_pass = gpu_pass and production_cpu_pass and declared_parity
                    for field, expected in (("cuda_quality_pass", gpu_pass), ("cpu_quality_pass", production_cpu_pass),
                                            ("cpu_cuda_numerical_parity", declared_parity), ("quality_pass", declared_pass)):
                        audit.check(name + "." + field + "_consistent", isinstance(run.get(field), bool) and run[field] == expected)
                    independently_qualified = bool(declared_pass and GAP_FLOOR <= train["gap"] <= GAP_TOL
                        and abs(train["gap"] - run["gap"]) <= PARITY_TOL)
                    time_to_quality = run["threshold_seconds"].get(str(GAP_TOL)) if independently_qualified else None
                    status = ("qualified" if independently_qualified else "cap_without_independent_quality"
                              if run["steps"] == run["cap"] else "final_numerical_quality_failure")
                    item = {"count": count, "seed": seed, "method": method, "weights": run["weights"],
                            "train": train, "held_nll": held["nll"], "independent_quality_pass": independently_qualified,
                            "status": status, "time_to_quality_seconds": time_to_quality,
                            "observed_fit_wall_seconds": run["fit_wall_seconds"],
                            "right_censor_seconds": run["fit_wall_seconds"] if status == "cap_without_independent_quality" else None,
                            "fit_plus_export_seconds": run["fit_wall_seconds"] + run["weight_export_seconds"]}
                    report["candidate_replays"].append(item); current.append(item); candidate_by_key[key] = item
                spread = max(x["train"]["nll"] for x in current) - min(x["train"]["nll"] for x in current)
                audit.close(label + ".pairwise_train_nll_spread", spread, panel["candidate_max_pair_nll_difference"])
                reference = replay(kernels["train"], panel["cpu_slsqp_weights"])
                receipt = panel["cpu_slsqp_receipt"]
                audit.close(label + ".cpu_slsqp_gap_replay", reference["gap"], receipt["gap"])
                audit.check(label + ".cpu_slsqp_quality_consistency", isinstance(receipt["quality_pass"], bool)
                            and receipt["quality_pass"] == (receipt["gap"] <= GAP_TOL))
                report["cpu_reference_replays"].append({"count": count, "seed": seed, "weights": panel["cpu_slsqp_weights"],
                    "train": reference, "reported_cpu_seconds": panel["cpu_slsqp_seconds"], "included_in_cuda_speed_ratios": False})
                comparison = [x["train"] for x in current] + [reference]
                best = min(x["nll"] for x in comparison)
                audit.check(label + ".convex_gap_vs_observed_objectives", all(x["nll"] - best <= x["gap"] + 2e-10 for x in comparison))
                panel_replays[label] = {"candidate_nll_spread": spread, "best_observed_train_nll": best}
            for seed in SEEDS:
                for field in ("times", "events", "speeds"):
                    audit.check(f"held_reused_across_counts.s{seed}.{field}",
                                np.array_equal(archive[f"n2048_s{seed}_held_{field}"], archive[f"n8192_s{seed}_held_{field}"]))
        report["panels"] = panel_replays
        controls = result.get("support_misspecification_control", [])
        audit.check("control_summary_two_rows", len(controls) == 2 and [c.get("support_kind") for c in controls] == ["correct", "wrong"])
        for control, support in zip(controls, (SUPPORT.tolist(), [.45, .75, 1.])):
            name = "control." + control["support_kind"]
            audit.check(name + ".summary_structure", control["support"] == support and valid_simplex(control["weights"])
                        and finite_number(control["gap"]) and control["gap"] >= GAP_FLOOR
                        and finite_number(control["held_nll"]) and isinstance(control["steps"], int) and 0 <= control["steps"] <= 200)
        report["support_control_status"] = "summary_structure_only_original_arrays_and_traces_absent"
        for baseline in ("mixture_em", "autograd_lbfgs", "autograd_adam"):
            pairs, excluded = [], []
            for count, seed in sorted(EXPECTED_PANELS):
                newton, other = candidate_by_key[(count, seed, "analytic_newton")], candidate_by_key[(count, seed, baseline)]
                if newton["independent_quality_pass"] and other["independent_quality_pass"]:
                    tn, tb = newton["time_to_quality_seconds"], other["time_to_quality_seconds"]
                    if tn is not None and tb is not None and tn > 0 and tb > 0:
                        pairs.append({"count": count, "seed": seed, "analytic_newton_seconds": tn,
                                      "baseline_seconds": tb, "baseline_divided_by_newton": tb/tn})
                    else:
                        audit.check(f"timing_positive.n{count}.s{seed}.{baseline}", False)
                else:
                    excluded.append({"count": count, "seed": seed, "analytic_newton_status": newton["status"], "baseline_status": other["status"]})
            report["paired_cuda_timing"][baseline] = {"qualified_pairs": pairs, "excluded_pairs": excluded,
                "median_paired_ratio": float(np.median([p["baseline_divided_by_newton"] for p in pairs])) if pairs else None,
                "denominator": 6, "timing_scope": "recorded first common-gap crossing; shared setup and export excluded; one run per panel"}
        report["quality_by_method"] = {m: {"independently_qualified": sum(x["independent_quality_pass"] for x in report["candidate_replays"] if x["method"] == m), "total": 6} for m in METHOD_CAPS}
        report["cost_records"] = {name: result[name] for name in ("import_seconds", "gpu_init_seconds", "warmup_seconds", "total_entry_wall_seconds_through_archive")}
        report["cost_records"]["panels"] = [{"count": p["count"], "seed": p["seed"],
            **{name: p[name] for name in ("prep_seconds", "host_to_cuda_seconds", "cpu_slsqp_seconds")}} for p in raw_panels]
        accounted = sum(result[name] for name in ("import_seconds", "gpu_init_seconds", "warmup_seconds"))
        accounted += sum(p[name] for p in raw_panels for name in ("prep_seconds", "host_to_cuda_seconds", "cpu_slsqp_seconds"))
        accounted += sum(r[name] for r in raw_runs for name in ("fit_wall_seconds", "weight_export_seconds"))
        report["cost_records"]["nonoverlapping_accounted_seconds"] = accounted
        report["cost_records"]["unattributed_entry_seconds"] = result["total_entry_wall_seconds_through_archive"] - accounted
        audit.check("nonoverlapping_costs_fit_total_entry", accounted <= result["total_entry_wall_seconds_through_archive"] + 1e-6)
    except Exception as error:
        report["exception"] = {"type": type(error).__name__, "message": str(error)}
        audit.check("validation_completed_without_exception", False)
    report["failed_checks"] = [x for x in audit.checks if not x["pass"]]
    report["artifact_validation_pass"] = not report["failed_checks"] and len(report["candidate_replays"]) == 24
    report["status"] = "accepted_with_stated_scope_limits" if report["artifact_validation_pass"] else "rejected_or_incomplete"
    return report


def self_test():
    """No actual cloud result is accessed; this checks validator primitives only."""
    tests = {}
    tests["simplex_accept_vertex"] = valid_simplex([1, 0, 0])
    for name, value in (("negative", [-.1, .6, .5]), ("nan", [np.nan, .5, .5]),
                        ("wrong_sum", [.2, .2, .2]), ("wrong_shape", [[.2, .5, .3]])):
        tests["simplex_reject_" + name] = not valid_simplex(value)
    for name, args in (("nan_event", ([.4], [np.nan], [.8])), ("pre_refractory_event", ([.1], [True], [.8]))):
        try:
            independent_log_kernel(*args)
            tests["reject_" + name] = False
        except ValueError:
            tests["reject_" + name] = True
    t, v, r = .43, .8, .65
    event = independent_log_kernel([t + REFRACTORY], [True], [v], np.array([r]))[0, 0]
    direct = math.log(r / (SIGMA * math.sqrt(2 * math.pi * t**3))) - (r-v*t)**2/(2*SIGMA**2*t)
    tests["ig_parameter_mapping_known_density"] = abs(event-direct) < 1e-13
    k = independent_log_kernel([.05], [False], [.8])
    tests["early_censor_log_survival_zero"] = bool((k == 0).all())
    degenerate = replay(np.zeros((7, 3)), [.2, .5, .3])
    tests["uninformative_kernel_zero_gap_nll"] = abs(degenerate["gap"]) < 1e-14 and abs(degenerate["nll"]) < 1e-14
    tests["complete_cohort_size"] = len(EXPECTED_RUNS) == 24 and len(EXPECTED_PANELS) == 6
    fake_run = {"method": "analytic_newton", "weights": [1/3]*3, "steps": 0, "cap": 200,
                "fit_wall_seconds": .2, "weight_export_seconds": 0., "objective_scaled": 0., "gap": 0.,
                "gradient_backward_calls": 0, "trace": [[0, 0., 0., .1]],
                "threshold_seconds": {key: .1 for key in THRESHOLDS}}
    audit = Audit()
    check_fit_record(audit, fake_run, "self_test_fixture", 200)
    tests["valid_structural_fixture_accepted"] = all(x["pass"] for x in audit.checks)
    audit = Audit()
    check_fit_record(audit, {**fake_run, "cap": 201}, "self_test_wrong_cap", 200)
    tests["wrong_cap_structural_fixture_rejected"] = any(not x["pass"] for x in audit.checks)
    tests = {name: bool(passed) for name, passed in tests.items()}
    return {"actual_cloud_artifacts_read": False, "tests": tests, "passed": all(tests.values()),
            "validator_sha256": sha256(__file__)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result")
    parser.add_argument("--observations")
    parser.add_argument("--source-dir")
    parser.add_argument("--output", required=True)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not args.self_test and (not args.result or not args.observations):
        parser.error("--result and --observations are required unless --self-test is selected")
    report = self_test() if args.self_test else validate(args.result, args.observations, args.source_dir)
    Path(args.output).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": args.output, "status": report.get("status", "self_test"),
                      "passed": report.get("passed", report.get("artifact_validation_pass")),
                      "failed_checks": len(report.get("failed_checks", []))}))
    return 0 if report.get("passed", report.get("artifact_validation_pass")) else 2


if __name__ == "__main__":
    sys.exit(main())
