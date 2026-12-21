"""Exploratory component removal on the sealed reproduction; no new fitting."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

ARMS = ("zero_jacobi", "zero_sequential", "reg_jacobi", "reg_sequential")
PINS = {
    "SOURCE_MANIFEST.json": "5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331",
    "FIT_SEAL.json": "11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0",
    "CALIBRATION_SEAL.json": "840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3",
    "RESULT.json": "28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    payload = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, mtime=0) if path.suffix == ".gz" else payload)


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def snapshot(root):
    return {str(p.relative_to(root)): {"bytes": p.stat().st_size, "sha256": sha(p)}
            for p in sorted(root.rglob("*")) if p.is_file()}


def scores(margin, labels):
    probability = np.exp(-np.logaddexp(0., -margin))
    return {
        "nll": float(np.mean(np.logaddexp(0., -(2*labels-1)*margin))),
        "brier": float(np.mean((probability-labels)**2)),
        "accuracy": float(np.mean((margin > 0) == labels)),
        "mean_square_margin": float(np.mean(margin*margin)),
        "panel_rms": float(np.sqrt(np.mean(margin*margin))),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    root, out = a.study.resolve(strict=True), a.output.resolve()
    if root == out or root in out.parents:
        p.error("output must be separate from the sealed study")
    out.mkdir(parents=True, exist_ok=False)
    begin = time.perf_counter_ns()
    for name, pin in PINS.items():
        if sha(root / name) != pin:
            raise ValueError("upstream identity differs: " + name)
    before = snapshot(root)
    write(out / "INPUTS.json.gz", {"pins": PINS, "files": before})
    rows, traces = [], {}
    model_mac = feature_products = unique_labels = 0
    for seed in range(2026122201, 2026122209):
        for rho in range(3):
            case = f"{seed}-{rho}"
            fit, cal, confirm = (root / x / case for x in ("fit", "calibration", "confirmation"))
            model_paths, profiles = read(fit / "MODELS.json"), read(cal / "PROFILES.json")
            models = {arm: arrays(fit / model_paths[arm]["path"]) for arm in ARMS}
            for task in (0, 1):
                for family in (0, 1):
                    stem = f"task{task}-family{family}"
                    data = arrays(confirm / "panels" / (stem + ".npz"))
                    pred = arrays(confirm / "predictions" / (stem + ".npz"))
                    episodes, labels = data["episodes"], data["labels"]
                    assert episodes.shape == (64, 6, 5) and np.array_equal(labels, pred["labels"])
                    context, first = episodes[:, 0, 2:], episodes[:, 0, :2]
                    feature = np.column_stack((first, context, (context[:, :, None] * first[:, None, :]).reshape(-1, 6)))
                    assert np.array_equal(feature, data["features"])
                    unique_labels += 64
                    feature_products += 64 * 6
                    for arm in ARMS:
                        model, alpha = models[arm], profiles[arm]["alpha"]
                        assert model["mem_weight"].shape == (11, 2) and model["mem_bias"].shape == (2,)
                        logits = feature @ model["mem_weight"] + model["mem_bias"]
                        memory = logits[:, 1] - logits[:, 0]
                        full = pred[arm + "__raw"]
                        assert np.array_equal(alpha * full, pred[arm + "__calibrated"])
                        model_mac += 64 * 11 * 2
                        components = {"full": full, "memory_only": memory, "prediction_residual": full-memory}
                        for component, margin in components.items():
                            key = f"{case}_{stem}_{arm}_{component}"
                            traces[key] = margin
                            for profile in ("raw", "original_full_alpha"):
                                observed = margin if profile == "raw" else alpha * margin
                                rows.append({
                                    "seed": seed, "rho_index": rho, "task": task,
                                    "family": family, "arm": arm, "component": component,
                                    "profile": profile, "alpha": float(alpha),
                                    **scores(observed, labels),
                                })
    assert len(rows) == 2304 and unique_labels == 6144 and model_mac == 540672
    grouped = {}
    for row in rows:
        key = (row["seed"], row["task"], row["arm"], row["component"], row["profile"])
        grouped.setdefault(key, []).append(row)
    seed_rows = []
    fields = ("nll", "brier", "accuracy", "mean_square_margin", "panel_rms")
    for key, group in sorted(grouped.items()):
        assert len(group) == 6
        seed_rows.append(dict(zip(("seed", "task", "arm", "component", "profile"), key),
            **{f: math.fsum(row[f] for row in group)/6 for f in fields}))
    assert len(seed_rows) == 384
    grand = []
    for task in (0, 1):
        for arm in ARMS:
            for component in ("full", "memory_only", "prediction_residual"):
                for profile in ("raw", "original_full_alpha"):
                    group = [r for r in seed_rows if (r["task"], r["arm"], r["component"], r["profile"]) == (task, arm, component, profile)]
                    assert len(group) == 8
                    means = {f: math.fsum(r[f] for r in group)/8 for f in fields}
                    grand.append({"task": task, "arm": arm, "component": component, "profile": profile,
                        **means, "pooled_rms": math.sqrt(means["mean_square_margin"])})
    contrasts = []
    for task in (0, 1):
        for arm in ARMS:
            for profile in ("raw", "original_full_alpha"):
                by_seed = {}
                for seed in range(2026122201, 2026122209):
                    values = {r["component"]: r["nll"] for r in seed_rows
                              if (r["seed"], r["task"], r["arm"], r["profile"]) == (seed, task, arm, profile)}
                    by_seed[str(seed)] = values["full"] - values["memory_only"]
                values = list(by_seed.values())
                contrasts.append({"task": task, "arm": arm, "profile": profile,
                    "contrast": "full_minus_jointly_trained_memory_only_nll", "by_seed": by_seed,
                    "mean": math.fsum(values)/8, "positive": sum(v > 0 for v in values),
                    "negative": sum(v < 0 for v in values), "equal": sum(v == 0 for v in values)})
    after = snapshot(root)
    assert after == before
    np.savez_compressed(out / "RAW_COMPONENT_MARGINS.npz", **traces)
    result = {
        "schema": "hepta.exploratory-component-removal.reproduction.v1",
        "status": "completed", "scope": "posthoc analysis of already seen fixed-protocol reproduction inputs",
        "source_script_sha256": sha(Path(__file__)), "upstream_pins": PINS,
        "research_samples_generated": 0, "fitting_calls": 0, "calibration_calls": 0, "native_calls": 0,
        "independent_confirmation": False, "adoption": False, "sampling_unit": "seed",
        "input_files_unchanged": len(before), "unique_observations": 6144,
        "panel_keys": len(rows), "seed_groups": len(seed_rows), "scored_row_uses": len(rows)*64,
        "memory_matmul_mac": model_mac, "public_feature_scalar_products": feature_products,
        "scoring_rows": len(rows)*64, "cost_scope": "MEM matmul and public feature products only; scoring/hash/I/O not counted as MAC",
        "wall_ns": time.perf_counter_ns()-begin,
        "components": "memory_only retains jointly trained MEM; prediction_residual=saved full minus recalculated MEM and includes subtraction roundoff",
        "alpha_rule": "original full-model alpha retained for all component scores; no component recalibration",
        "rms_rule": "panel_rms is mean of panel RMS; pooled_rms is sqrt of pooled second moment",
        "grand_means": grand, "paired_seed_contrasts": contrasts,
    }
    write(out / "PANELS.json.gz", rows)
    write(out / "SEEDS.json", seed_rows)
    write(out / "RESULT.json", result)
    print(json.dumps({"status": "completed", "result_sha256": sha(out / "RESULT.json"),
        "input_files_unchanged": len(before), "panel_keys": len(rows),
        "reg_jacobi_new": [x for x in grand if x["task"] == 1 and x["arm"] == "reg_jacobi"],
        "reg_new_contrasts": [x for x in contrasts if x["task"] == 1 and x["arm"].startswith("reg_")],
        "wall_ns": result["wall_ns"]}))


if __name__ == "__main__":
    main()
