"""Read-only rank diagnostics on sealed, already exposed TRAIN features."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time

import numpy as np


PINS = {
    "MANIFEST.json": "bb41583c49fb2032e2ea742999769f89490a58aae530041483bf817c12b5558b",
    "HEAD_SEAL.json": "f6c88fb8132b335ee6ddf451ebf330c703e3a07a30fe689fc5f2dc1f854741e8",
    "RESULTS.json": "f008b7f6742d042f0a0be0d67ab2f5d5e34eeba80a88c6aeeabf635eeb592f4e",
    "heads.npz": "65d0afc676586cc80473bc3be2268f85fde75946ab6d67895c50e3e06d9e1003",
    "learning_arrays.npz": "c621f30a41bccb9f65b2cb7417ffefae7827138666f28083f17eaa69e8fdd113",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def spectrum(matrix):
    singular = np.linalg.svd(matrix, compute_uv=False)
    if not np.isfinite(singular).all() or singular[0] <= 0:
        raise ArithmeticError("invalid_training_spectrum")
    threshold = max(matrix.shape) * np.finfo(np.float64).eps * singular[0]
    energy = (singular / singular[0]) ** 2
    return {
        "shape": list(matrix.shape),
        "singular_values": singular.tolist(),
        "numeric_rank": int(np.count_nonzero(singular > threshold)),
        "numeric_rank_absolute_threshold": float(threshold),
        "relative_rank_descriptive_only": {
            str(t): int(np.count_nonzero(singular > t * singular[0]))
            for t in (1e-6, 1e-4, 1e-2)
        },
        "participation_ratio": float(energy.sum() ** 2 / np.dot(energy, energy)),
        "top_six_energy_fraction": float(energy[:6].sum() / energy.sum()),
        "smallest_to_largest_singular_ratio": float(singular[-1] / singular[0]),
        "numerical_full_column_rank_at_stated_threshold": bool(
            np.count_nonzero(singular > threshold) == matrix.shape[1]
        ),
        "qualification": "numerical rank at the stated threshold, not an exact real-arithmetic rank proof",
    }


def run(source, output):
    began = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    for name, expected in PINS.items():
        if sha(source / name) != expected:
            raise ValueError("sealed_training_source_changed:" + name)
    records = json.loads((source / "RESULTS.json").read_text())["records"]
    rows = []
    with np.load(source / "heads.npz", allow_pickle=False) as heads, np.load(
        source / "learning_arrays.npz", allow_pickle=False
    ) as arrays:
        for record in records:
            key = f"{record['seed']}__{record['arm']}"
            selected = "iteration0_axis0"
            for iteration in record["iterations"]:
                for trial in iteration["trials"]:
                    if trial["accepted"]:
                        selected = f"iteration{iteration['iteration']}_step{trial['step']}"
            scale = heads[key + "__scale"]
            if scale.shape != (26,) or not np.isfinite(scale).all() or np.any(scale <= 0):
                raise ValueError("original_training_scale")
            for stage, tag in (("baseline", "iteration0_axis0"), ("selected", selected)):
                name = key + "__" + tag + "__train_feature"
                feature = arrays[name]
                if feature.ndim != 3 or feature.shape[-1] != 26 or not np.isfinite(feature).all():
                    raise ValueError("original_training_feature")
                matrix = (feature / scale).reshape(-1, 26)
                rows.append({
                    "seed": record["seed"], "backend": record["arm"], "stage": stage,
                    "array_name": name, "feature_shape": list(feature.shape),
                    "feature_sha256": hashlib.sha256(feature.tobytes(order="C")).hexdigest(),
                    "normalization": "original frozen TRAIN scale; no added centering",
                    "ambient": spectrum(matrix), "fast_only": spectrum(matrix[:, :24]),
                })
    result = {
        "schema": "hepta.exposed-train-rank.v1", "source": str(source), "source_sha256": PINS,
        "script_sha256": sha(__file__), "rows": rows,
        "diagnostic_only": True, "rank_not_used_for_hyperparameter_selection": True,
        "new_model_steps": 0, "new_fits": 0, "new_populations": 0,
        "heldout_arrays_read": False, "old_unknown_recomputed": False,
        "old_six_seed_observed": 5, "old_six_seed_unknown": 1,
        "seconds": time.perf_counter() - began,
        "process_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    (output / "RESULTS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + chr(10))
    (output / "MANIFEST.json").write_text(json.dumps({"RESULTS.json": sha(output / "RESULTS.json")}) + chr(10))
    print(json.dumps({"rows": len(rows), "seconds": result["seconds"], "summary": [
        {"seed": r["seed"], "backend": r["backend"], "stage": r["stage"],
         "rank": r["ambient"]["numeric_rank"], "dimension": 26,
         "participation_ratio": r["ambient"]["participation_ratio"]} for r in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.source, args.output)
