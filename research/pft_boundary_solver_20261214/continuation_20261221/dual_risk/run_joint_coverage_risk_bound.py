"""Bound joint old/exposed64 risk using immutable retained probability cuts."""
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
from joint_coverage_risk_bound import JointCoverageRisk, path_loss_gradient


ROOT = Path(__file__).resolve().parent
PARENT = ROOT/"fresh64/actual_v1/PARENT_STATISTICS.npz"
ANCHORS = {"original95": "zero_risk_minimum_energy_local_v3", "design951": "zero_risk_design_energy_local_v1"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key:archive[key].copy() for key in archive.files}


def run(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    files = [Path(__file__).resolve(), ROOT/"joint_coverage_risk_bound.py",
        ROOT/"test_joint_coverage_risk_bound.py", ROOT/"inputs/INPUTS.npz", PARENT,
        ROOT/"fresh64/actual_v1/PUBLIC_ARTIFACTS.json"]
    for folder in ANCHORS.values():
        files += [ROOT/folder/"RESULTS.json", ROOT/folder/"CANDIDATE.npz"]
    hashes = {str(path.relative_to(ROOT)):digest(path) for path in files}
    protocol = dict(schema="hepta.pft.joint-coverage-risk-bound.protocol.v1",
        source_and_input_sha256=hashes, original_rho=.95,
        old_risk_definition="sum((R96@U)^2)/(2*96)",
        exposed64_risk_definition="sum((S64@U)^2)/(2*64)",
        joint_objective="old_risk+exposed64_risk", old_budget=.000025, exposed64_budget=.000025,
        necessary_joint_budget=.00005, exact_protection="P16@U=0", relaxed_protection_tolerance=.00001,
        probability_source="previously frozen INPUTS.npz teacher H/z/frozen mass",
        exposed64_feature_source="published actual_v1 PARENT_STATISTICS.npz: fresh64_hidden",
        exposed64_status="already exposed by prior model evaluation; retrospective geometry only",
        fixed_probability_cuts=list(ANCHORS), multiplier_choices=["retained_original_energy_mu", "analytic_tangent_optimum_mu"],
        actual_convex_candidate_fit="not performed if a validated tangent lower separates the necessary joint budget",
        strict_interval_infeasibility_claim=False, actual_mean_nll_impossibility_claim=False,
        new_model_calls=0, new_network_backprop_calls=0, new_unseen_panel_access=False,
        candidate_archive_mutation=False, acceptance_gates_changed=False)
    with (output/"PROTOCOL.json").open("x") as stream:
        json.dump(protocol, stream, indent=2); stream.write("\n")
    started = time.monotonic()
    published = json.loads((ROOT/"fresh64/actual_v1/PUBLIC_ARTIFACTS.json").read_text())["files"]["PARENT_STATISTICS.npz"]
    if digest(PARENT) != published["sha256"] or PARENT.stat().st_size != published["bytes"]:
        raise ValueError("published parent feature archive binding differs")
    data, actual = load(ROOT/"inputs/INPUTS.npz"), load(PARENT)
    identical = {}
    for actual_key, old_key in (("protection_hidden", "protection_hidden"),
        ("calibration_hidden", "calibration_hidden"), ("transfer_hidden", "transfer_hidden"),
        ("teacher_hidden", "teacher_hidden"), ("teacher_selected_logits", "teacher_writable_logits"),
        ("targets", "targets"), ("writable", "writable")):
        identical[actual_key] = bool(actual[actual_key].dtype == data[old_key].dtype
            and np.array_equal(actual[actual_key], data[old_key]))
    if not all(identical.values()):
        raise ValueError("old feature/teacher identities differ from the actual parent")
    frozen_difference = float(np.max(np.abs(actual["teacher_frozen_logmass"]-data["teacher_frozen_logsumexp"])))
    if frozen_difference > 2e-13:
        raise ValueError("teacher frozen-mass grouping differs from registered old cache")
    p = data["protection_hidden"].astype(float)
    r = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
    s = actual["fresh64_hidden"].astype(float)
    if p.shape != (16, 128) or r.shape != (96, 128) or s.shape != (64, 128):
        raise ValueError("registered joint-risk panel dimensions differ")
    geometry = JointCoverageRisk(p, r, s)
    mapping = {int(token): j for j, token in enumerate(data["writable"])}
    targets = np.array([mapping[int(token)] for token in data["targets"]], dtype=np.int64)
    alpha, tau, budget = -math.log(.95), .00001, .000025
    bounds, anchors, witnesses = {}, {}, {}
    for label, folder in ANCHORS.items():
        optimization = json.loads((ROOT/folder/"RESULTS.json").read_text())["optimization"]
        anchor = load(ROOT/folder/"CANDIDATE.npz")["ideal_update"]
        loss, gradient = path_loss_gradient(data["teacher_hidden"], data["teacher_writable_logits"],
            data["teacher_frozen_logsumexp"], targets, anchor)
        parameters = geometry.tangent_parameters(anchor, loss, gradient, alpha)
        anchors[label] = dict(path_loss=loss, path_probability=math.exp(-loss),
            retained_optimization_accepted=optimization["accepted"],
            original_probability_feasible_diagnostic=bool(loss <= alpha), **geometry.risks(anchor))
        bounds[label] = {}
        for kind, mu in (("retained_mu", optimization["multiplier"]),
                         ("optimized_tangent_mu", parameters["optimal_nonnegative_mu"])):
            bound = geometry.bound(anchor, loss, gradient, alpha, mu, protection_tolerance=tau)
            bounds[label][kind] = bound.diagnostics
            witnesses[label+"_"+kind+"_equality_multiplier"] = bound.equality_multiplier
            witnesses[label+"_"+kind+"_quadratic_tangent_minimizer"] = bound.quadratic_tangent_minimizer
    available = {source+"/"+kind: report for source, group in bounds.items() for kind, report in group.items()
                 if report["accepted"]}
    if not available:
        raise ValueError("no accepted original-coordinate lower bound")
    best = max(available, key=lambda key:available[key]["joint_dual_lower_bound"])
    relaxed_best = max(available, key=lambda key:available[key]["relaxed_protection_joint_lower"])
    lower = max(0., available[best]["joint_dual_lower_bound"])
    relaxed = max(0., available[relaxed_best]["relaxed_protection_joint_lower"])
    separated = lower > 2*budget
    feasible_anchors = [a["joint_risk"] for a in anchors.values()
                        if a["original_probability_feasible_diagnostic"] and a["protection_max"] <= 1e-8]
    result = dict(protocol=protocol, input_identity_checks=identical,
        teacher_frozen_mass_max_abs_difference=frozen_difference,
        exposed64_feature_array_sha256=hashlib.sha256(np.ascontiguousarray(actual["fresh64_hidden"]).tobytes()).hexdigest(),
        geometry=geometry.geometry, bounds=bounds, retained_anchor_measurements=anchors,
        all_four_lower_diagnostics_accepted=len(available)==4,
        best_source=best, joint_minimum_lower_diagnostic=lower,
        retained_feasible_joint_upper_diagnostic=min(feasible_anchors) if feasible_anchors else None,
        necessary_joint_budget=2*budget, joint_budget_separated_F64_diagnostic=separated,
        lower_to_necessary_budget_ratio=lower/(2*budget),
        fresh_risk_lower_if_old_risk_at_most_budget=lower-budget,
        best_relaxed_protection_source=relaxed_best, relaxed_protection_joint_lower_diagnostic=relaxed,
        relaxed_joint_budget_separated_F64_diagnostic=relaxed > 2*budget,
        relaxed_fresh_risk_lower_if_old_at_most_budget=relaxed-budget,
        joint_budget_is_necessary_not_sufficient_for_two_individual_budgets=True,
        actual_mean_nll_feasibility_decided=False, new_generalization_claim=False,
        actual_convex_candidate_fits=0, fixed_cut_dual_multiplier_optimizations=2,
        stopped_after_sufficient_separation=separated,
        source_and_inputs_unchanged=all(digest(path)==hashes[str(path.relative_to(ROOT))] for path in files),
        environment=dict(python=sys.version, numpy=np.__version__, scipy=scipy.__version__, platform=platform.platform()),
        wall_seconds=time.monotonic()-started)
    np.savez_compressed(output/"DUAL_WITNESSES.npz", **witnesses)
    with (output/"RESULTS.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({key:result[key] for key in ("all_four_lower_diagnostics_accepted", "best_source",
        "joint_minimum_lower_diagnostic", "retained_feasible_joint_upper_diagnostic", "necessary_joint_budget",
        "joint_budget_separated_F64_diagnostic", "lower_to_necessary_budget_ratio",
        "fresh_risk_lower_if_old_risk_at_most_budget", "relaxed_protection_joint_lower_diagnostic",
        "actual_convex_candidate_fits", "source_and_inputs_unchanged", "wall_seconds")}, indent=2))
