"""Arithmetic on original results only: no new learner, encoder or future forecast."""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_online import sha, write


def run(args):
    began = time.perf_counter()
    training = args.root / "training"
    evaluation = args.root / "evaluation"
    if sha(training / "MANIFEST.json") != "de51976ee5da753013d11c59f833d8eb1cd1bc97e99297bd59d4a34bb279d5e3":
        raise ValueError("original_training_result_changed")
    if sha(args.features) != "87ed1fd331326fee62487246861679cb2e088b2af1c35e5e754cad5830556669":
        raise ValueError("original_feature_cache_changed")
    for root in (training, evaluation):
        for path, expected in json.loads((root / "MANIFEST.json").read_text()).items():
            if sha(root / path) != expected:
                raise ValueError("original_result_member_changed")
    result = json.loads((evaluation / "RESULTS.json").read_text())
    records = []
    with np.load(args.features, allow_pickle=False) as data, np.load(evaluation / "PREDICTIONS.npz", allow_pickle=False) as pred:
        for row in result["records"]:
            name, model, continuation = row["name"], row["model"], row["continuation"]
            proposals = json.loads((training / "proposals" / (name + ".json")).read_text())
            y = data[f"{continuation}__{model}__y"]
            old = pred[name + "__frozen_future"]
            new = pred[name + "__future"]
            error, change = old - y[None, 64:], new - old
            cross = 2 * np.mean(error * change, axis=(1, 2))
            norm = np.mean(change ** 2, axis=(1, 2))
            actual = np.asarray(row["final_future"]["per_view_output_mse"]) - row["initial_future"]["per_view_output_mse"]
            if np.max(abs(actual - cross - norm)) > 2e-12:
                raise ArithmeticError("stored_error_decomposition")
            with np.load(training / "models" / (name + ".npz"), allow_pickle=False) as state:
                x = data[f"{continuation}__{model}__x"][:, :64]
                frozen = x @ state["initial_weight"]
                before = np.mean((frozen - y[None, :64]) ** 2, axis=(1, 2))
                prequential = state["prequential"].transpose(1, 0, 2, 3)
                after = np.mean((prequential - y[None, :64]) ** 2, axis=(1, 2))
            ratios = np.asarray(row["future_family_mse_ratios"])
            record = {"name": name, "method": row["method"], "model": model,
                      "accepted": row["cost"]["label_updates_accepted"], "attempts": len(proposals),
                      "first_rejected_label_index": next((i for i, p in enumerate(proposals) if not p["accepted"]), None),
                      "accepted_per_eight_frame_block": [sum(p["accepted"] for p in proposals if b * 8 <= p["frame"] < (b + 1) * 8) for b in range(8)],
                      "rejected_by_mse": sum(not p["accepted"] and p["old_train_maximum_mse_ratio"] > 1.05 for p in proposals),
                      "rejected_by_mesh": sum(not p["accepted"] and p["old_train_maximum_mesh_nmse"] > 1e-4 for p in proposals),
                      "future_both_families_improve_all_views": bool(np.all(ratios < 1)),
                      "future_both_families_worsen_all_views": bool(np.all(ratios > 1)),
                      "future_ten_percent_any_family_view": bool(np.any(ratios <= .9)),
                      "old_train_retention_pass": row["retention"]["train"]["per_view_retention_pass"],
                      "old_validation_retention_pass": row["retention"]["validation"]["per_view_retention_pass"],
                      "future_mesh_pass": max(row["final_future"]["mesh_nmse"]) <= 1e-4,
                      "old_validation_mesh_pass": row["retention"]["validation"]["mesh_pass"],
                      "future_error_cross_term": cross.tolist(), "future_change_squared": norm.tolist(),
                      "prequential_to_frozen_output_mse_ratio": (after / np.maximum(before, 1e-300)).tolist(),
                      "known_projection_matvecs": 0 if row["method"] == "full_nlms" else 2 * len(proposals),
                      "known_equal_qr_factorizations": row["cost"]["qr_factorizations"],
                      "known_equal_guard_evaluations": row["cost"]["proposal_guard_evaluations"]}
            records.append(record)
    output = {"schema": "hepta.online-readout-postresult-arithmetic.v1", "records": records,
              "input_manifests": {str(p / "MANIFEST.json"): sha(p / "MANIFEST.json") for p in (training, evaluation)},
              "source_sha256": sha(__file__), "seconds": time.perf_counter() - began,
              "new_encoder_steps": 0, "new_fits": 0, "new_candidate_predictions_on_future": 0,
              "diagnostic_frozen_train_decoder_matmuls": 24, "diagnostic_frozen_train_scalar_predictions": 49152,
              "gate_thresholds_changed": False, "new_candidates": 0}
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "DIAGNOSTICS.json", output)
    print(json.dumps({"rows": len(records), "seconds": output["seconds"], "summary": records}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "features", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
