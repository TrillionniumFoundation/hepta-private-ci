"""Retained-array dual bound calculation; does not refit or load a model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
from positive_risk_tangent_bound import direct_path_loss_gradient, positive_risk_tangent_bound


ROOT = Path(__file__).resolve().parent
ANCHORS = {"original95": "zero_risk_minimum_energy_local_v3",
           "design951": "zero_risk_design_energy_local_v1"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    files = [Path(__file__).resolve(), ROOT/"positive_risk_tangent_bound.py",
             ROOT/"zero_risk_minimum_energy_v3.py", ROOT/"inputs/INPUTS.npz"]
    for folder in ANCHORS.values():
        files.extend([ROOT/folder/"RESULTS.json", ROOT/folder/"CANDIDATE.npz", ROOT/folder/"PROTOCOL.json"])
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in files}
    protocol = dict(schema="hepta.pft.positive-risk-tangent-bound.protocol.v1",
        source_and_input_sha256=hashes, original_rho=.95, risk_budget=.000025,
        relaxed_protection_tolerance=.00001,
        risk_factor="stack(exposed calibration64, exposed transfer32)/sqrt(96)",
        fixed_probability_multipliers="retained accepted original95 and design951 reports",
        scalar_eta_optimization="bounded monotone derivative root, no candidate refit",
        maximum_bracket_doublings=80, maximum_root_iterations=256,
        original_coordinate_recomputation=True, ordinary_F64_diagnostic=True,
        strict_interval_bound=False, unseen_panel_reads=0, fresh64_access=False,
        new_model_forward_calls=0, new_network_backprop_calls=0,
        existing_run_files_modified=False)
    (output/"PROTOCOL.json").write_text(json.dumps(protocol, indent=2)+"\n")
    with np.load(ROOT/"inputs/INPUTS.npz", allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    mapping = {int(token): j for j, token in enumerate(data["writable"])}
    targets = np.array([mapping[int(token)] for token in data["targets"]], dtype=np.int64)
    h, z = data["teacher_hidden"].astype(float), data["teacher_writable_logits"].astype(float)
    frozen = data["teacher_frozen_logsumexp"].astype(float)[:, None]
    p = data["protection_hidden"].astype(float)
    risk_rows = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
    f = risk_rows/np.sqrt(len(risk_rows))
    alpha, budget, tau = -math.log(.95), .000025, .00001
    bounds, arrays, primary, stored = {}, {}, None, None
    for name, folder in ANCHORS.items():
        optimization = json.loads((ROOT/folder/"RESULTS.json").read_text())["optimization"]
        if not optimization["accepted"]:
            raise ValueError("retained anchor must have passed its registered original-space gate")
        with np.load(ROOT/folder/"CANDIDATE.npz", allow_pickle=False) as archive:
            anchor = archive["ideal_update"].copy()
            if name == "design951":
                primary, stored = anchor.copy(), archive["fp32_cache_update"].copy()
        loss, gradient = direct_path_loss_gradient(h, z, frozen, targets, anchor)
        bound = positive_risk_tangent_bound(p, f, anchor, loss, gradient,
            optimization["multiplier"], alpha, budget, protection_tolerance=tau)
        bounds[name] = bound.diagnostics
        bounds[name]["retained_report_loss_difference"] = loss-optimization["path_loss"]
        bounds[name]["anchor_energy"] = .5*float(np.sum(anchor**2))
        arrays[name+"_equality_multiplier"] = bound.equality_multiplier
        arrays[name+"_quadratic_surrogate_minimizer"] = bound.quadratic_surrogate_minimizer
        arrays[name+"_anchor_gradient"] = gradient
    accepted = {name: report for name, report in bounds.items() if report["accepted"]}
    exact_choices = {"trivial_nonnegative_energy": 0.}
    relaxed_choices = {"trivial_nonnegative_energy": 0.}
    exact_choices.update({name: report["dual_lower_bound"] for name, report in accepted.items()})
    relaxed_choices.update({name: report["relaxed_protection_dual_lower_bound"] for name, report in accepted.items()})
    exact_choice, relaxed_choice = max(exact_choices, key=exact_choices.get), max(relaxed_choices, key=relaxed_choices.get)
    lower, relaxed_lower = exact_choices[exact_choice], relaxed_choices[relaxed_choice]

    def measure(candidate):
        loss, _ = direct_path_loss_gradient(h, z, frozen, targets, candidate)
        energy = .5*float(np.sum(candidate**2))
        risk = .5*float(np.sum((f @ candidate)**2))
        protection = float(np.max(np.abs(p @ candidate)))
        return dict(energy=energy, path_loss=loss, path_probability=math.exp(-loss),
            risk96=risk, protection_max=protection,
            relaxed_protection_feasible_diagnostic=bool(loss <= alpha and risk <= budget and protection <= tau),
            gap_to_relaxed_protection_lower=energy-relaxed_lower,
            relative_gap_to_relaxed_protection_lower=(energy-relaxed_lower)/relaxed_lower if relaxed_lower > 0 else None)

    primary_metrics, stored_metrics = measure(primary), measure(stored)
    primary_metrics.update(gap_to_exact_protection_lower=primary_metrics["energy"]-lower,
        relative_gap_to_exact_protection_lower=(primary_metrics["energy"]-lower)/lower if lower > 0 else None,
        exact_protection_feasibility_is_only_F64_residual_diagnostic=True)
    result = dict(protocol=protocol, bounds=bounds,
        all_bound_diagnostics_accepted=len(accepted)==len(ANCHORS),
        best_exact_protection_source=exact_choice, best_exact_protection_lower=lower,
        best_relaxed_protection_source=relaxed_choice, best_relaxed_protection_lower=relaxed_lower,
        design951_ideal_candidate=primary_metrics, design951_fp32_cache_candidate=stored_metrics,
        positive_risk_exact_optimum_claim=False,
        quadratic_surrogate_minimizers_are_not_probability_feasible_candidate_claims=True,
        source_and_input_unchanged=all(digest(path)==hashes[str(path.relative_to(ROOT))] for path in files),
        environment=dict(python=sys.version, platform=platform.platform(), numpy=np.__version__, scipy=scipy.__version__),
        wall_seconds=time.monotonic()-started)
    np.savez(output/"DUAL_WITNESSES.npz", **arrays)
    (output/"RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({key:result[key] for key in ("all_bound_diagnostics_accepted",
        "best_exact_protection_source", "best_exact_protection_lower",
        "best_relaxed_protection_source", "best_relaxed_protection_lower",
        "design951_ideal_candidate", "design951_fp32_cache_candidate",
        "source_and_input_unchanged", "wall_seconds")}, indent=2))
