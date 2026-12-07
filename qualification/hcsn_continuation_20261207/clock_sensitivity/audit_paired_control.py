"""Give the ordinary double-step control the same paired-rate optimization."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from positive_paired import PairedRateNetwork, forward
from probe_mesh import promoted_model
from study_profiles import ARMS, HERE, KEYS, PRIOR, extended_model, one_thread, sha, write
from robust_head import CONDITIONS


def legacy_pair(arm, dt, params, x, tables, manifest):
    model = extended_model(arm, dt/2, tables, manifest)
    if arm != "tanh":
        model = PairedRateNetwork(model)
    signal = np.repeat(x.astype(float), 2, axis=1)
    start = time.perf_counter()
    result = model.forward(params, signal)
    seconds = time.perf_counter()-start
    return result, seconds


def audit(source, candidate, out):
    one_thread()
    for root in (source, candidate):
        sealed = json.loads((root/"SEAL.json").read_text())
        for name, digest in sealed.get("sha256", sealed).items():
            if name != "protocol_sha256" and sha(root/name) != digest:
                raise ValueError("changed cached input: " + name)
    original = json.loads((source/"FIT.json").read_text())
    arrays = np.load(source/"fit_arrays.npz", allow_pickle=False)
    heads = np.load(source/"candidates.npz", allow_pickle=False)
    reference = np.load(candidate/"features.npz", allow_pickle=False)
    frozen = np.load(PRIOR/"robustness_results/candidates.npz", allow_pickle=False)
    seed = original["hidden_seed"]
    params = {k: frozen[f"{seed}__hidden__{k}"].astype(float) for k in KEYS}
    tables = np.load(HERE.parent/"frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent/"TABLES.json").read_text())
    out.mkdir(parents=True, exist_ok=False)
    write(out/"PROTOCOL.json", {"purpose": "shared-optimization attribution, no refitting or confirmation",
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE/"positive_paired.py", HERE/"positive_taylor.py")},
        "source_seal": sha(source/"SEAL.json"), "candidate_seal": sha(candidate/"SEAL.json"),
        "model_seed": seed, "all_arms": ARMS, "primary_paired_repeats": 3,
        "ordinary_control_changed_only_in_rate_implementation": True})
    rows, costs, features = [], [], {}
    for arm in ARMS:
        choice = next(r for r in original["selection"] if r["profile"] == "legacy64_x2" and r["arm"] == arm)
        prefix = f"legacy64_x2__{arm}__"
        weight = heads[prefix+"grid_weights"][choice["stable_index"]]
        center, scale = heads[prefix+"center"], heads[prefix+"scale"]
        for split in ("train", "validation"):
            features[f"{arm}__{split}"] = []
            for ci, condition in enumerate(CONDITIONS):
                x, y = arrays[f"{split}__{condition}__x"].astype(float), arrays[f"{split}__{condition}__y"]
                dt = .0125 if condition == "half_step" else .00625 if condition == "quarter_step" else .025
                run, seconds = legacy_pair(arm, dt, params, x, tables, manifest)
                value = run["features"]
                old = arrays[f"legacy64_x2__{arm}__{split}"][ci]
                prediction = ((value-center)/scale) @ weight[:-1]+weight[-1]
                previous = ((old-center)/scale) @ weight[:-1]+weight[-1]
                rows.append({"arm": arm, "split": split, "condition": condition, "encoder_seconds": seconds,
                    "feature_max_abs_change": float(abs(value-old).max()),
                    "prediction_max_abs_change": float(abs(prediction-previous).max()),
                    "previous_mse": float(np.mean((previous-y)**2)), "same_head_mse": float(np.mean((prediction-y)**2)),
                    "mass_error": run["mass_error"], "minimum_state": run["minimum_state"]})
                features[f"{arm}__{split}"].append(value)
                if arm != "hcsn":
                    continue
                for repeat in range(3):
                    order = ("paired64", "legacy64_x2_paired") if (ci+repeat+(split=="validation")) % 2 else ("legacy64_x2_paired", "paired64")
                    for profile in order:
                        if profile == "paired64":
                            model = promoted_model(arm, dt, tables, manifest)
                            start = time.perf_counter(); actual = forward(model, params, x)["features"]; elapsed = time.perf_counter()-start
                            expected = reference[f"{arm}__{split}"][ci]
                        else:
                            result, elapsed = legacy_pair(arm, dt, params, x, tables, manifest)
                            actual, expected = result["features"], value
                        if not np.array_equal(actual, expected):
                            raise AssertionError("paired measurement changed the declared numerical work")
                        costs.append({"split": split, "condition": condition, "repeat": repeat,
                                      "order": order, "profile": profile, "seconds": elapsed})
        print("completed optimized legacy control " + arm, flush=True)
    times = {p: sum(r["seconds"] for r in costs if r["profile"] == p) for p in ("paired64", "legacy64_x2_paired")}
    np.savez_compressed(out/"features.npz", **{k: np.asarray(v) for k, v in features.items()})
    write(out/"AUDIT.json", {"rows": rows, "paired_costs": costs, "summed_seconds": times,
        "candidate_to_optimized_control_cost": times["paired64"]/times["legacy64_x2_paired"],
        "encoder_calls": len(rows)+len(costs), "head_fits": 0, "confirmation_accessed": False})
    write(out/"MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.source, args.candidate, args.output)
