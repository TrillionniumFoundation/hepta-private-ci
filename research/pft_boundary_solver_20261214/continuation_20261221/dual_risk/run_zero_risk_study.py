"""New computation on already exposed, frozen fixed-feature arrays only."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from scipy.special import logsumexp
from probability_dual_risk import zero_risk_probability_candidate, compressed_path_loss


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(data, update, f):
    token_map = {int(t): j for j, t in enumerate(data["writable"])}
    outcome = {"energy": .5 * float(np.sum(update**2)),
               "risk96": .5 * float(np.sum((f @ update)**2))}
    for panel in ("teacher", "protection", "calibration", "transfer"):
        hidden = data[panel + "_hidden"].astype(float)
        logits = data[panel + "_writable_logits"].astype(float)
        shift = hidden @ update
        parent_partition = data[panel + "_log_partition"]
        partition = logsumexp(np.column_stack((logits + shift,
                               data[panel + "_frozen_logsumexp"])), axis=1)
        target_shift = np.array([shift[i, token_map[int(label)]] if int(label) in token_map else 0.
                                for i, label in enumerate(data[panel + "_labels"])])
        delta_nll = partition - parent_partition - target_shift
        kl = partition - parent_partition - np.sum(np.exp(logits-parent_partition[:, None])*shift, axis=1)
        outcome[panel] = {"rows": len(hidden), "mean_nll_change": float(np.mean(delta_nll)),
                          "max_abs_nll_change": float(np.max(np.abs(delta_nll))),
                          "mean_forward_kl": float(np.mean(kl)),
                          "max_abs_writable_logit_change": float(np.max(np.abs(shift)))}
    local_targets = np.array([token_map[int(t)] for t in data["targets"]], dtype=np.int64)
    loss, conditional = compressed_path_loss(data["teacher_hidden"].astype(float),
        data["teacher_writable_logits"].astype(float), data["teacher_frozen_logsumexp"], local_targets, update)
    outcome.update(path_loss=loss, path_probability=float(np.exp(-loss)),
                   empirical_abs_mean_nll_bound=2*float(np.sqrt(outcome["risk96"])))
    return outcome


def run(inputs, output):
    started = time.monotonic()
    inputs, output = Path(inputs).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).resolve().parent
    protocol_path = output / "PROTOCOL.json"
    if protocol_path.exists():
        raise RuntimeError("fresh output directory required; execution is not overwritten")
    protocol = dict(schema="hepta.pft.zero-risk-probability.protocol.v1",
        input_sha256=digest(inputs), solver_sha256=digest(source / "probability_dual_risk.py"),
        runner_sha256=digest(Path(__file__).resolve()), rho=.95, design_rho=.951,
        zero_risk_panel="exposed calibration64 plus exposed transfer32", hard_protection_rows=16,
        solver="bounded HiGHS LP minimizing reduced-coordinate infinity norm",
        margin="log(q/expm1(-log(design_rho)/n)) with q writable classes and one frozen bucket",
        installed_cache_risk_budget=.000025, installed_protection_max=1e-5,
        install_simulation="(parent_rows_F64+update_T_F64).astype(F32), subtract exact parent F32 values",
        source_data_are_already_exposed=True, new_model_calls=0, new_backprop_calls=0,
        new_unseen_quality_panel_loaded=False, optimization_global_energy_claim=False,
        inference="a feasible construction can disprove extrapolating an affine-logit floor to the original probability task")
    protocol_path.write_text(json.dumps(protocol, indent=2)+"\n")
    with np.load(inputs, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    r = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
    f = r / np.sqrt(len(r))
    token_map = {int(t): j for j, t in enumerate(data["writable"])}
    local_targets = np.array([token_map[int(t)] for t in data["targets"]], dtype=np.int64)
    update, report = zero_risk_probability_candidate(data["teacher_hidden"],
        data["teacher_writable_logits"], data["teacher_frozen_logsumexp"], local_targets,
        data["protection_hidden"], f, rho=protocol["rho"], design_rho=protocol["design_rho"])
    result = dict(protocol=protocol, constructor=report,
        comparators={name:evaluate(data, data[name], f)
                     for name in ("archived_kappa0_update", "archived_kappa10_update")})
    if update is not None:
        parent = data["parent_rows"].astype(float)
        installed = (parent + update.T).astype(np.float32).astype(float).T - parent.T
        result["ideal_candidate"] = evaluate(data, update, f)
        result["fp32_cache_candidate"] = evaluate(data, installed, f)
        measured = result["fp32_cache_candidate"]
        result["fp32_cache_joint_gate"] = bool(measured["path_probability"] >= protocol["rho"]
            and measured["risk96"] <= protocol["installed_cache_risk_budget"]
            and measured["protection"]["max_abs_writable_logit_change"] <= protocol["installed_protection_max"])
        np.savez(output / "CANDIDATE.npz", ideal_update=update, fp32_cache_update=installed)
    result["input_unchanged"] = digest(inputs) == protocol["input_sha256"]
    result["wall_seconds"] = time.monotonic()-started
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.inputs, args.output)
    print(json.dumps({"constructor":result["constructor"],
                      "ideal":result.get("ideal_candidate"),
                      "fp32_cache":result.get("fp32_cache_candidate"),
                      "gate":result.get("fp32_cache_joint_gate"),
                      "wall_seconds":result["wall_seconds"]}, indent=2, allow_nan=False))
