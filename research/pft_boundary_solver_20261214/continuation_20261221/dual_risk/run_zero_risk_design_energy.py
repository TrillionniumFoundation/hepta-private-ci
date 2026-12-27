"""Frozen exposed-array optimization; retains the earlier LP comparator."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
from run_zero_risk_study import digest, evaluate
from zero_risk_minimum_energy_v3 import solve_zero_risk_minimum_energy, V2


def run(inputs, initial_candidate, output):
    started = time.monotonic()
    inputs, initial_candidate, output = Path(inputs).resolve(), Path(initial_candidate).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if (output / "PROTOCOL.json").exists():
        raise RuntimeError("fresh output directory required")
    source = Path(__file__).resolve().parent
    files = [source/"zero_risk_minimum_energy_v3.py", source/"run_zero_risk_design_energy.py",
             source/"run_zero_risk_study.py", source/"probability_dual_risk.py",
             V2/"path_probability_floor.py", V2/"newton_cg_refinement.py", inputs, initial_candidate]
    protocol = dict(schema="hepta.pft.zero-risk-design-energy.protocol.v1",
        source_and_input_sha256={str(path.relative_to(source)) if path.is_relative_to(source) else str(path):digest(path) for path in files},
        rho=.95, design_rho=.951, objective="0.5*||U||_F^2", zero_risk_rows="exposed calibration64+transfer32",
        hard_protection_rows=16, initializer="retained strict Slater feasible LP candidate",
        solver="SLSQP with original-coordinate strong-convex Lagrangian lower bound",
        maximum_kkt_newton_steps=4, maximum_cg_iterations=1024, maximum_kkt_backtracks=24, maximum_full_vocabulary_boundary_restoration_evaluations=82, maximum_iterations=1000, maximum_loss_evaluations=10000, time_limit_seconds=90,
        installed_cache_risk_budget=.000025, installed_protection_max=1e-5,
        installed_candidate_rounding="F64 parent+planned update, round to F32, subtract exact parent F32",
        global_positive_risk_budget_energy_optimum=False, new_unseen_quality_panel_reads=0,
        new_model_forward_calls=0, new_network_backprop_calls=0,
        candidate_selection="No fresh panel is loaded; rejected optimality is retained, not overwritten")
    (output/"PROTOCOL.json").write_text(json.dumps(protocol, indent=2)+"\n")
    with np.load(inputs, allow_pickle=False) as archive:
        data = {key:archive[key].copy() for key in archive.files}
    with np.load(initial_candidate, allow_pickle=False) as archive:
        initial = archive["ideal_update"].copy()
    r = np.vstack((data["calibration_hidden"],data["transfer_hidden"])).astype(float)
    f = r/np.sqrt(len(r))
    mapping = {int(t):j for j,t in enumerate(data["writable"])}
    targets = np.array([mapping[int(t)] for t in data["targets"]], dtype=np.int64)
    update, report = solve_zero_risk_minimum_energy(data["teacher_hidden"], data["teacher_writable_logits"],
        data["teacher_frozen_logsumexp"], targets, data["protection_hidden"], f, initial, rho=.951)
    parent = data["parent_rows"].astype(float)
    installed = (parent+update.T).astype(np.float32).astype(float).T-parent.T
    candidate = evaluate(data, installed, f)
    joint = bool(report["accepted"] and candidate["path_probability"] >= .95
                 and candidate["risk96"] <= .000025
                 and candidate["protection"]["max_abs_writable_logit_change"] <= 1e-5)
    result = dict(protocol=protocol, optimization=report, lp_comparator=evaluate(data,initial,f),
                  ideal_candidate=evaluate(data,update,f), fp32_cache_candidate=candidate,
                  fp32_cache_joint_gate=joint, wall_seconds=time.monotonic()-started,
                  source_and_input_unchanged=all(digest(path)==protocol["source_and_input_sha256"]
                     [str(path.relative_to(source)) if path.is_relative_to(source) else str(path)] for path in files))
    np.savez(output/"CANDIDATE.npz", ideal_update=update, fp32_cache_update=installed)
    (output/"RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--initial", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.inputs, args.initial, args.output)
    print(json.dumps({"accepted":result["optimization"]["accepted"],
        "energy":result["optimization"]["energy"], "dual_gap":result["optimization"]["dual_gap"],
        "stationarity":result["optimization"]["original_stationarity_norm"],
        "optimizer_status":result["optimization"]["optimizer_message"],
        "fp32_cache_candidate":result["fp32_cache_candidate"],
        "joint_gate":result["fp32_cache_joint_gate"], "wall_seconds":result["wall_seconds"]},indent=2))
