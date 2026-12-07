"""Reuse completed development data/controls and fit only the new candidate."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from cayley import forward
from directional_head import fit
from probe_mesh import promoted_model
from study_profiles import ARMS, HERE, KEYS, PRIOR, one_thread, sha, write
from robust_head import CONDITIONS


def develop(source, out, method="cayley"):
    if method == "half_euler":
        from positive_half_euler import forward as integrate
        profile_name, source_name, document = "half_euler64", "positive_half_euler.py", "HALF_EULER_DERIVATION.md"
    elif method == "second":
        from positive_second import forward as integrate
        profile_name, source_name, document = "second64", "positive_second.py", "SECOND_DERIVATION.md"
    elif method == "paired":
        from positive_paired import forward as integrate
        profile_name, source_name, document = "paired64", "positive_paired.py", "PAIRED_RATES.md"
    elif method == "cubic":
        from positive_cubic import forward as integrate
        profile_name, source_name, document = "cubic64", "positive_cubic.py", "CUBIC_DERIVATION.md"
    elif method == "taylor":
        from positive_taylor import forward as integrate
        profile_name, source_name, document = "taylor64", "positive_taylor.py", "TAYLOR_DERIVATION.md"
    else:
        integrate = forward
        profile_name, source_name, document = "cayley64", "cayley.py", "CAYLEY_DERIVATION.md"
    one_thread()
    sealed = json.loads((source / "SEAL.json").read_text())
    for name, expected in sealed["sha256"].items():
        if sha(source / name) != expected:
            raise ValueError("changed completed development input: " + name)
    old = json.loads((source / "FIT.json").read_text())
    seed = old["hidden_seed"]
    stored = np.load(source / "fit_arrays.npz", allow_pickle=False)
    tables = np.load(HERE.parent / "frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    hidden = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    params = {k: hidden[f"{seed}__hidden__{k}"].astype(float) for k in KEYS}
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {
        "purpose": "development after v1 cost failure, not confirmation",
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE / source_name, HERE / document,
                                                    HERE / "positive_taylor.py", HERE / "positive_paired.py")},
        "parent_fit_seal_sha256": sha(source / "SEAL.json"), "model_seed": seed,
        "arms": ARMS, "views": CONDITIONS, "candidates_per_arm": 32,
        "prior_profiles_recomputed": False, "new_population_generation": False,
        "confirmation_accessed": False, "budget_and_task_gates_unchanged": True})
    began, rows, choices, arrays, candidates, comparison = time.perf_counter(), [], [], {}, {}, []
    for arm in ARMS:
        features, targets = {}, {}
        for split in ("train", "validation"):
            features[split], targets[split] = [], []
            for condition in CONDITIONS:
                x = stored[f"{split}__{condition}__x"]
                targets[split].append(stored[f"{split}__{condition}__y"])
                dt = .0125 if condition == "half_step" else .00625 if condition == "quarter_step" else .025
                start = time.perf_counter()
                model = promoted_model(arm, dt, tables, manifest)
                setup = time.perf_counter()-start
                start = time.perf_counter()
                run = integrate(model, params, x.astype(float))
                elapsed = time.perf_counter()-start
                features[split].append(run.pop("features"))
                run.pop("final_state")
                rows.append({"arm": arm, "split": split, "condition": condition,
                             "encoder_seconds": elapsed, "setup_seconds": setup, **run})
            features[split], targets[split] = np.asarray(features[split]), np.asarray(targets[split])
            arrays[f"{arm}__{split}"] = features[split]
        result = fit(features["train"], targets["train"], features["validation"], targets["validation"])
        for name in ("center", "scale", "grid_weights", "grid_validation_predictions"):
            candidates[f"{arm}__{name}"] = result.pop(name)
        choices.append({"profile": profile_name, "arm": arm, **result})
        for item in [r for r in old["selection"] if r["arm"] == arm] + [choices[-1]]:
            selected = item["grid"][item["stable_index"]]
            timing = rows if item["profile"] == profile_name else [r for r in old["rows"] if r["profile"] == item["profile"]]
            comparison.append({"arm": arm, "profile": item["profile"], "selected": selected,
                               "encoder_seconds": sum(r["encoder_seconds"] for r in timing if r["arm"] == arm)})
        print(f"completed {profile_name} development arm {arm}", flush=True)
    np.savez_compressed(out / "features.npz", **arrays)
    np.savez_compressed(out / "candidates.npz", **candidates)
    write(out / "FIT.json", {"hidden_seed": seed, "rows": rows, "selection": choices,
                             "encoder_calls": len(rows), "head_fits": 32*len(choices),
                             "seconds": time.perf_counter()-began, "confirmation_accessed": False})
    write(out / "COMPARISON.json", {"rows": comparison, "development_only": True,
                                    "old_control_timings_reused": True})
    write(out / "SEAL.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--method", choices=("cayley", "taylor", "cubic", "paired", "second", "half_euler"), default="cayley")
    args = parser.parse_args()
    develop(args.source, args.output, args.method)
