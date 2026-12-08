"""Target-informed TRAIN projection: separate span residual from estimator bias."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_rank import PINS


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def decomposition(target, projected, actual, output_scale):
    irreducible = target - projected
    within_span = projected - actual
    error = target - actual
    values = {"actual_mse": np.mean(error ** 2, axis=0),
              "span_residual_mse": np.mean(irreducible ** 2, axis=0),
              "within_span_mse": np.mean(within_span ** 2, axis=0),
              "cross_term": 2 * np.mean(irreducible * within_span, axis=0),
              "target_energy": np.mean(target ** 2, axis=0)}
    mismatch = values["actual_mse"] - values["span_residual_mse"] - values["within_span_mse"] - values["cross_term"]
    if np.max(abs(mismatch)) > 2e-12 or np.max(abs(values["cross_term"])) > 2e-12:
        raise ArithmeticError("global_train_orthogonal_decomposition")
    families = {}
    for name, columns in (("linear_filter", slice(0, 2)), ("nonlinear_coupled_flow", slice(2, 4))):
        families[name] = {n: float(v[columns].mean()) for n, v in values.items()}
        family = families[name]
        family["span_residual_fraction_of_actual_error"] = family["span_residual_mse"] / max(family["actual_mse"], 1e-300)
        family["actual_nmse"] = family["actual_mse"] / family["target_energy"]
        family["oracle_train_nmse"] = family["span_residual_mse"] / family["target_energy"]
    return {"normalized_output_units": {k: v.tolist() for k, v in values.items()},
            "physical_output_units": {k: (v * output_scale ** 2).tolist() for k, v in values.items()},
            "family_normalized_output_units": families, "identity_maximum_error": float(abs(mismatch).max()),
            "global_orthogonality_cross_maximum": float(abs(values["cross_term"]).max())}


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, expected in PINS.items():
        if sha(args.training / name) != expected:
            raise ValueError("original_TRAIN_source:" + name)
    label_sha = "fc8b8f9d3e44d007b5bc20aad4400fb737af466eba38c29961f2bd144c194872"
    if sha(args.labels) != label_sha:
        raise ValueError("original_label_cache")
    with np.load(args.labels, allow_pickle=False) as data:
        target = data["train_target"].copy()  # No validation member is decoded.
    records = json.loads((args.training / "RESULTS.json").read_text())["records"]
    rows, saved = [], {"original_train_target": target}
    svd_seconds = projection_seconds = 0.
    with np.load(args.training / "heads.npz", allow_pickle=False) as heads, np.load(
            args.training / "learning_arrays.npz", allow_pickle=False) as features:
        for record in records:
            key = f"{record['seed']}__{record['arm']}"
            selected = "iteration0_axis0"
            for iteration in record["iterations"]:
                for trial in iteration["trials"]:
                    if trial["accepted"]:
                        selected = f"iteration{iteration['iteration']}_step{trial['step']}"
            for stage, tag in (("baseline", "iteration0_axis0"), ("selected", selected)):
                name = key + "__" + stage
                feature = features[key + "__" + tag + "__train_feature"]
                scale, output_scale = heads[key + "__scale"], heads[key + "__output_scale"]
                x = (feature / scale).reshape(-1, 26)
                y = (target / output_scale).reshape(-1, 4)
                weight = heads[key + "__" + ("baseline_weights" if stage == "baseline" else "learned_weights")]
                started = time.perf_counter()
                left, singular, _ = np.linalg.svd(x, full_matrices=False)
                svd_seconds += time.perf_counter() - started
                threshold = max(x.shape) * np.finfo(float).eps * singular[0]
                keep = singular > threshold
                started = time.perf_counter()
                coordinates = left[:, keep].T @ y
                projected = left[:, keep] @ coordinates
                actual = x @ weight
                projection_seconds += time.perf_counter() - started
                orthogonality = float(abs(left[:, keep].T @ (y - projected)).max())
                if orthogonality > 2e-12:
                    raise ArithmeticError("TRAIN_projector_orthogonality")
                values = decomposition(y, projected, actual, output_scale)
                energy = np.zeros((26, 4));energy[keep] = coordinates ** 2 / len(x)
                rows.append({"model": key, "stage": stage, "rank": int(keep.sum()),
                             "numeric_threshold": float(threshold), "smallest_singular_to_threshold": float(singular[-1] / threshold),
                             "singular_values": singular.tolist(), "target_energy_per_singular_direction": energy.tolist(),
                             "target_energy_in_low_relative_singular_directions": {str(cut): energy[singular / singular[0] < cut].sum(axis=0).tolist() for cut in (1e-2, 1e-4, 1e-6, 1e-8)},
                             "orthogonality_maximum": orthogonality, **values})
                for suffix, value in (("oracle_train_prediction", projected), ("actual_train_prediction", actual),
                                      ("span_residual", y - projected), ("within_span_error", projected - actual)):
                    saved[name + "__" + suffix] = value
    np.savez_compressed(args.output / "DECOMPOSITION.npz", **saved)
    result = {"schema": "hepta.original-TRAIN-oracle-projection.v1", "rows": rows,
              "source_sha256": sha(__file__), "original_training_pins": PINS, "original_train_labels_cache_sha256": label_sha,
              "new_svd_decompositions": 12, "target_informed_train_oracle_projections": 12,
              "oracle_output_coordinates_per_projection": 4, "original_decoder_matmuls": 12,
              "svd_seconds": svd_seconds, "target_projection_seconds": projection_seconds,
              "supervised_computation": True, "new_encoder_steps": 0, "future_or_validation_arrays_decoded": False,
              "published_candidate_weights": 0, "new_future_candidate_evaluations": 0,
              "diagnostic_only_not_a_predictive_candidate": True,
              "per_view_components_need_not_be_orthogonal": True,
              "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "old_clock_observed": 5, "old_clock_unknown": 1, "old_unknown_recomputed": False}
    (args.output / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "MANIFEST.json").write_text(json.dumps({p.name: sha(p) for p in args.output.iterdir() if p.is_file()}) + "\n")
    print(json.dumps({"seconds": result["seconds"], "rows": [{"model": r["model"], "stage": r["stage"],
          "rank": r["rank"], "families": r["family_normalized_output_units"], "cross_max": r["global_orthogonality_cross_maximum"]} for r in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "labels", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
