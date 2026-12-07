"""Development-only Cayley clock and double-work comparison on all nine arms."""
import argparse
import json
from pathlib import Path
from functools import partial
import time

import numpy as np

from cayley import forward, rate_admission
from probe_mesh import INDICES, SEEDS, promoted_model
from study_profiles import ARMS, DT, HERE, KEYS, PRIOR, encode, sha, write


def compare(source, out, method="cayley"):
    if method == "half_euler":
        from positive_half_euler import forward as integrate
        from positive_taylor import admission
        admit = partial(admission, full_order=3, half_order=1)
        profile_name, source_name, document = "half_euler64", "positive_half_euler.py", "HALF_EULER_DERIVATION.md"
    elif method == "second":
        from positive_second import forward as integrate
        from positive_taylor import admission
        admit = partial(admission, full_order=2)
        profile_name, source_name, document = "second64", "positive_second.py", "SECOND_DERIVATION.md"
    elif method == "paired":
        from positive_paired import forward as integrate
        from positive_taylor import admission
        admit = partial(admission, full_order=3)
        profile_name, source_name, document = "paired64", "positive_paired.py", "PAIRED_RATES.md"
    elif method == "cubic":
        from positive_cubic import forward as integrate
        from positive_taylor import admission
        admit = partial(admission, full_order=3)
        profile_name, source_name, document = "cubic64", "positive_cubic.py", "CUBIC_DERIVATION.md"
    elif method == "taylor":
        from positive_taylor import forward as integrate, admission as admit
        profile_name, source_name, document = "taylor64", "positive_taylor.py", "TAYLOR_DERIVATION.md"
    else:
        integrate, admit = forward, rate_admission
        profile_name, source_name, document = "cayley64", "cayley.py", "CAYLEY_DERIVATION.md"
    population = source / "population_870701.npz"
    original = json.loads((source / "EVALUATION.json").read_text())
    if sha(population) != original["artifacts"][population.name]:
        raise ValueError("changed development population")
    tables = np.load(HERE.parent / "frozen_tables.npz", allow_pickle=False)
    manifest = json.loads((HERE.parent / "TABLES.json").read_text())
    heads = np.load(PRIOR / "robustness_results/candidates.npz", allow_pickle=False)
    x = np.load(population, allow_pickle=False)["id__x"][list(INDICES)].astype(np.float64)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "PROTOCOL.json", {
        "purpose": "development, previously observed data; no fitting or qualification",
        "source_sha256": {p.name: sha(p) for p in (Path(__file__), HERE / source_name, HERE / document,
                                                    HERE / "positive_taylor.py", HERE / "positive_paired.py")},
        "population_sha256": sha(population), "arms": ARMS, "model_seeds": SEEDS,
        "indices": INDICES, "nominal_meshes": DT,
        "profiles": ["legacy64_x2", profile_name], "no_clipped_rates": True,
        "head": "unchanged archived ridge with FP64 arithmetic", "confirmation_accessed": False})
    rows, pairs, arrays = [], [], {}
    for seed in SEEDS:
        params = {k: heads[f"{seed}__hidden__{k}"].astype(float) for k in KEYS}
        for arm in ARMS:
            weights, center, scale = (heads[f"{seed}_{arm}__{n}"].astype(float)
                                      for n in ("weights", "center", "scale"))
            for profile in ("legacy64_x2", profile_name):
                features, predictions = [], []
                for dt in DT:
                    signal = np.repeat(x, round(.025/dt), axis=1)
                    if profile == "legacy64_x2":
                        value, metrics = encode(profile, arm, dt, params, signal, tables, manifest)
                    else:
                        model = promoted_model(arm, dt, tables, manifest)
                        began = time.perf_counter()
                        result = integrate(model, params, signal)
                        seconds = time.perf_counter()-began
                        value = result.pop("features")
                        result.pop("final_state")
                        metrics = {"encoder_seconds": seconds, **result}
                    features.append(value)
                    predictions.append(((value-center)/scale) @ weights[:-1]+weights[-1])
                    rows.append({"seed": seed, "arm": arm, "profile": profile, "dt": dt, **metrics})
                features, predictions = np.asarray(features), np.asarray(predictions)
                arrays[f"{seed}_{arm}_{profile}__features"] = features
                arrays[f"{seed}_{arm}_{profile}__predictions"] = predictions
                for index, dt in enumerate(DT[:-1]):
                    pairs.append({"seed": seed, "arm": arm, "profile": profile, "dt": dt,
                                  "mean_feature_difference": float(np.linalg.norm(features[index]-features[index+1], axis=1).mean()),
                                  "mean_output_difference": float(abs(predictions[index]-predictions[index+1]).mean())})
        print(f"completed {profile_name} diagnostic seed {seed}", flush=True)
    admission = {f"{arm}:{dt}": admit(promoted_model(arm, dt, tables, manifest))
                 for arm in ARMS for dt in DT}
    np.savez_compressed(out / "features_predictions.npz", **arrays)
    write(out / "RESULTS.json", {"rows": rows, "pairs": pairs, "global_rate_admission": admission})
    write(out / "MANIFEST.json", {p.name: sha(p) for p in sorted(out.glob("*")) if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--method", choices=("cayley", "taylor", "cubic", "paired", "second", "half_euler"), default="cayley")
    args = parser.parse_args()
    compare(args.source, args.output, args.method)
