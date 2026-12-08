"""A new process consumes sealed learned bytes on the subsequent interval."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from train_online import sha, write
from online_rule import metrics


def future_score(x, y, w):
    prediction = x @ w
    error = prediction - y[None]
    mse = np.mean(error ** 2, axis=(1, 2))
    zero = np.mean(y ** 2, axis=(0, 1))
    family_mse = mse.reshape(2, 2, 2).mean(axis=-1)
    family_zero = zero.reshape(2, 2).mean(axis=-1)
    mesh = np.mean((prediction[0] - prediction[1]) ** 2, axis=(0, 1))
    return prediction, {"per_view_output_mse": mse.tolist(), "family_mse": family_mse.tolist(),
                        "family_nmse": (family_mse / family_zero).tolist(), "mesh_nmse": mesh.tolist()}


def retained(x, y, old, new):
    initial_mse, initial_mesh = metrics(x, y, old)
    mse, mesh = metrics(x, y, new)
    floor = 128 * np.finfo(float).eps * np.maximum(1., abs(initial_mse))
    return {"initial_mse": initial_mse.tolist(), "final_mse": mse.tolist(),
            "mse_ratios": (mse / np.maximum(initial_mse, 1e-300)).tolist(),
            "initial_mesh_nmse": initial_mesh.tolist(), "mesh_nmse": mesh.tolist(),
            "per_view_retention_pass": bool(np.all(mse <= 1.05 * initial_mse + floor)),
            "mesh_pass": bool(mesh.max() <= 1e-4)}


def run(args):
    began = time.perf_counter()
    if sha(args.features) != args.features_sha256 or sha(args.training / "MANIFEST.json") != args.training_manifest:
        raise ValueError("sealed_evaluation_inputs_changed")
    pins = json.loads((args.training / "MANIFEST.json").read_text())
    for path, expected in pins.items():
        if sha(args.training / path) != expected:
            raise ValueError("complete_training_artifact_changed:" + path)
    summary = json.loads((args.training / "TRAINING_SUMMARY.json").read_text())
    if summary["full_features_sha256"] != args.features_sha256:
        raise ValueError("training_and_future_full_input_binding")
    if summary["pid"] == os.getpid():
        raise AssertionError("new_inference_process_required")
    args.output.mkdir(parents=True, exist_ok=False)
    records, predictions = [], {}
    with np.load(args.features, allow_pickle=False) as data:
        for trained in summary["models"]:
            name, model, continuation = trained["name"], trained["model"], trained["continuation"]
            with np.load(args.training / "models" / (name + ".npz"), allow_pickle=False) as state:
                weight, original = state["weight"], state["initial_weight"]
                if not np.array_equal(original, data[model + "__initial_weight"]):
                    raise ValueError("original_decoder_binding")
                x, y = data[f"{continuation}__{model}__x"], data[f"{continuation}__{model}__y"]
                baseline, before = future_score(x[:, 64:], y[64:], original)
                after, score = future_score(x[:, 64:], y[64:], weight)
                predictions[name + "__future"] = after
                predictions[name + "__frozen_future"] = baseline
                ratios = np.asarray(score["family_mse"]) / np.maximum(before["family_mse"], 1e-300)
                retention = {phase: retained(data[model + "__old_" + phase + "_x"],
                                            data[model + "__old_" + phase + "_y"], original, weight)
                             for phase in ("train", "validation")}
                validation = retention["validation"]
                practical = bool(np.all(ratios <= .9) and validation["per_view_retention_pass"]
                                 and validation["mesh_pass"] and max(score["mesh_nmse"]) <= 1e-4)
                error = state["prequential"] - y[:64, None]
                prequential = np.mean(error ** 2, axis=(0, 2)).tolist()
                records.append({"name": name, "model": model, "method": trained["method"], "continuation": continuation,
                                "model_sha256": trained["model_sha256"], "initial_future": before, "final_future": score,
                                "future_family_mse_ratios": ratios.tolist(), "retention": retention,
                                "prequential_per_view_output_mse": prequential,
                                "different_future_prediction_count": int(np.count_nonzero(after != baseline)),
                                "practical_candidate_gate": practical, "cost": trained["cost"],
                                "weight_change_norm": trained["weight_change_norm"]})
    np.savez_compressed(args.output / "PREDICTIONS.npz", **predictions)
    result = {"schema": "hepta.cold-online-readout-evaluation.v1", "training_manifest": args.training_manifest,
              "features_sha256": args.features_sha256, "records": records,
              "gate_passes": sum(r["practical_candidate_gate"] for r in records), "candidates": len(records),
              "pid": os.getpid(), "training_pid": summary["pid"], "seconds": time.perf_counter() - began,
              "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "evaluation_updates": 0, "new_encoder_steps": 0, "authority": "UNANCHORED",
              "old_clock_observed": 5, "old_clock_unknown": 1, "old_unknown_recomputed": False}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: sha(p) for p in sorted(args.output.iterdir()) if p.is_file()})
    print(json.dumps({k: result[k] for k in ("gate_passes", "candidates", "pid", "training_pid", "seconds")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("features", "training", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("features-sha256", "training-manifest"):
        parser.add_argument("--" + name, required=True)
    run(parser.parse_args())
