"""Measure the actual internal one-step defect at common physical times."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evaluate_raw_norm import ARMS, DT, model_for
from bounds import aggregate_age, step_lipschitz

SEEDS = (860201, 860239)
INDICES = (0, 17, 511)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def promoted_model(arm, dt, tables, manifest):
    """Promote frozen table bytes, not recomputed quadrature or learned geometry."""
    model = model_for(arm, dt, tables, manifest)
    model.dtype, model.t = np.dtype(np.float64), np.float64
    model.geo = {k: value.astype(np.float64) for k, value in model.geo.items()}
    for name in ("features", "alpha", "threshold", "gain"):
        if hasattr(model, name):
            setattr(model, name, getattr(model, name).astype(np.float64))
    return model


def advance(model, state, params, x):
    y = (state @ model.features).reshape(len(state), -1)
    raw = x @ params["input"].T + params["bias"] + y @ params["recurrent"].T
    return model.step(state, 30 * np.tanh(raw / 30))[0]


def probe(arm, dt, params, x, tables, manifest):
    coarse = promoted_model(arm, dt, tables, manifest)
    fine = promoted_model(arm, dt / 2, tables, manifest)
    project = (lambda p: p) if arm == "tanh" else (lambda p: aggregate_age(p, 2))
    p, q = coarse.initial(len(x)), fine.initial(len(x))
    mass_upper = 1.00001
    gain = step_lipschitz(coarse, params["recurrent"], mass_upper)
    state_bound = np.zeros(len(x))
    history, min_state, max_mass_error = [], 0., 0.
    factor = round(.025 / dt)
    for n in range(40 * factor):
        drive = x[:, n // factor]
        projected = project(q)
        comparison = advance(coarse, projected, params, drive)
        p = advance(coarse, p, params, drive)
        q = advance(fine, advance(fine, q, params, drive), params, drive)
        error = abs(project(q) - p).sum(axis=(1, 2))
        defect = abs(project(q) - comparison).sum(axis=(1, 2))
        state_bound = gain * state_bound + defect
        history.append(np.stack((error, defect, state_bound)))
        if arm != "tanh":
            min_state = min(min_state, float(p.min()), float(q.min()))
            max_mass_error = max(max_mass_error, float(abs(p.sum(-1)-1).max()),
                                 float(abs(q.sum(-1)-1).max()))
            if max_mass_error > mass_upper - 1 or min_state < -1e-12:
                raise AssertionError("trajectory left the declared probability domain")
    history = np.asarray(history)
    if np.any(history[:, 0] > history[:, 2] + 1e-11):
        raise AssertionError("discrete accumulated defect bound failed")
    coarse_feature = (p @ coarse.features).reshape(len(x), -1)
    fine_feature = (q @ fine.features).reshape(len(x), -1)
    feature_delta = np.linalg.norm(coarse_feature - fine_feature, axis=1)
    feature_gain = float(np.linalg.norm(coarse.features, axis=1).max())
    if np.any(feature_delta > feature_gain * history[-1, 0] + 1e-11):
        raise AssertionError("feature observation bound failed")
    rates_bound = None
    if arm != "tanh":
        up, down = coarse.rates(np.asarray([[-30., 30.]]))
        rates_bound = float((up + down).max())
    return {"arm": arm, "coarse_dt": dt, "fine_dt": dt / 2, "one_step_gain_bound": gain,
            "max_measured_state_l1": float(history[:, 0].max()),
            "final_mean_state_l1": float(history[-1, 0].mean()),
            "max_local_defect_l1": float(history[:, 1].max()),
            "final_max_state_bound": float(history[-1, 2].max()),
            "max_bound_utilization": float(np.max(np.divide(history[:, 0], history[:, 2],
                                             out=np.zeros_like(history[:, 0]), where=history[:, 2] > 0))),
            "final_mean_feature_l2": float(feature_delta.mean()),
            "maximum_mass_error": max_mass_error, "minimum_state": min_state,
            "max_exit_rate_at_drive_extrema": rates_bound}, history


def run(source, out):
    population = source / "population_870701.npz"
    old = json.loads((source / "EVALUATION.json").read_text())
    if sha(population) != old["artifacts"][population.name]:
        raise ValueError("changed diagnostic population")
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    table_path = HERE.parent / "frozen_tables.npz"
    if sha(table_path) != manifest["sha256"]:
        raise ValueError("changed frozen tables")
    tables = np.load(table_path, allow_pickle=False)
    candidate = HERE.parent / "raw_norm_repair/artifacts/candidates.npz"
    heads = np.load(candidate, allow_pickle=False)
    x = np.load(population, allow_pickle=False)["id__x"][list(INDICES)].astype(np.float64)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE / "bounds.py")},
        "population_sha256": sha(population), "candidate_sha256": sha(candidate),
        "tables_sha256": manifest["sha256"], "model_seeds": SEEDS, "latent_indices": INDICES,
        "all_arms": ARMS, "mesh_pairs": [[dt, dt/2] for dt in DT[:-1]],
        "profile": "FP64 dynamics promoted from frozen FP32 table and hidden parameter bytes",
        "scope": "diagnostic local defect and discrete bound; no convergence theorem or task evaluation",
        "data_observed_previously": True, "selection": False, "fit": False,
        "external_packet_adapter_used": False,
    })
    rows, trajectories = [], {}
    for seed in SEEDS:
        params = {k: heads[f"{seed}__hidden__{k}"].astype(np.float64)
                  for k in ("input", "bias", "recurrent")}
        for arm in ARMS:
            for dt in DT[:-1]:
                row, history = probe(arm, dt, params, x, tables, manifest)
                rows.append({"seed": seed, **row})
                trajectories[f"{seed}_{arm}_{dt}"] = history
        print(json.dumps({"seed": seed, "completed_pairs": len(rows)}), flush=True)
    np.savez_compressed(out / "trajectories.npz", **trajectories)
    write(out / "RESULTS.json", {"rows": rows, "shape_per_trajectory": "coarse_time, error/defect/bound, example"})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.source, args.output)
