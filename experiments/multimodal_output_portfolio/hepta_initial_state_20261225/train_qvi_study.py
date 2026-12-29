"""One frozen model-fit run, followed only by critic-fit/validation exports.

Confirmation rows are never forwarded or scored by this entry point. A later
entry point must load the frozen weights and frozen validation choices.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np

import joint_model as model
from verify_joint_model import verify


INPUT_SHA = "da44c1aef01f0c1461c572e634a1a13dc798b0384eefb03e1511e4ff6773a40f"
SPLITS = {"model_fit": (0, 512), "critic_fit": (512, 1024), "validation": (1024, 1280)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_inputs(path):
    if sha(path) != INPUT_SHA:
        raise ValueError("input archive differs from frozen protocol")
    with np.load(path, allow_pickle=False) as archive:
        pixels, labels, order = (archive[k].copy() for k in ("pixels", "labels", "order"))
    if pixels.shape != (1797, 64) or labels.shape != (1797,) or sorted(order.tolist()) != list(range(1797)):
        raise ValueError("invalid frozen input layout")
    images = pixels.astype(np.float64)/16
    observed = np.where(model.VISIBLE, images, 0.)
    mean = observed[order[:512]].mean(0)
    return images, observed, labels, order, mean


def fit(parameters, observed, labels, images, mean, arm, eta):
    first = {name: np.zeros_like(value) for name, value in parameters.items()}
    second = {name: np.zeros_like(value) for name, value in parameters.items()}
    centered = observed-mean
    records = []
    start = time.perf_counter()
    for update in range(1, 241):
        loss, gradients, metrics = model.train_step(parameters, centered, labels, images[:, model.MISSING], arm, eta)
        norm = float(np.sqrt(sum(np.sum(g*g) for g in gradients.values())))
        scale = min(1., 5./max(norm, 1e-300))
        for name, value in parameters.items():
            gradient = gradients[name]*scale
            first[name] = .9*first[name]+.1*gradient
            second[name] = .999*second[name]+.001*gradient**2
            direction = (first[name]/(1-.9**update))/(np.sqrt(second[name]/(1-.999**update))+1e-8)
            parameters[name] = np.clip(value-.01*direction, -16., 16.)
        if update == 1 or update % 20 == 0:
            record = {"update": update, "pre_update_loss": loss, "gradient_norm": norm,
                      "gradient_scale": scale, "elapsed_seconds": time.perf_counter()-start, **metrics}
            records.append(record)
            print(json.dumps({"training": record}), flush=True)
    return records, time.perf_counter()-start


def export_split(parameters, arm, images, observed, labels, indices, mean, output):
    """Counterfactual offline exports; their full-depth work is measured."""
    rows = {name: [] for name in ("outputs", "encoded", "readout", "state", "visible_features")}
    maximum_mass_error, events = 0., 0.
    start = time.perf_counter()
    for offset in range(0, len(indices), 128):
        selected = indices[offset:offset+128]
        cache = model.forward(parameters, observed[selected]-mean, arm)
        rows["outputs"].append(cache["outputs"])
        rows["encoded"].append(cache["encoded"])
        rows["readout"].append(cache["features"])
        if arm != "direct":
            trace = cache["trace"]
            rows["state"].append(np.stack([trace.state(d).flat() for d in model.DEPTHS], axis=1))
            rows["visible_features"].append(model.observable_features(cache))
            maximum_mass_error = max(maximum_mass_error, *(s.state.validate() for s in trace.steps))
            events += float(sum(s.events.sum() for s in trace.steps))
    arrays = {name: np.concatenate(parts, axis=0) for name, parts in rows.items() if parts}
    arrays.update(indices=indices, targets=images[indices], observed=observed[indices], labels=labels[indices])
    np.savez_compressed(output, **arrays)
    return {"rows": len(indices), "wall_seconds": time.perf_counter()-start,
            "maximum_mass_error": maximum_mass_error, "expected_first_passage_events": events,
            "qvi_tick_examples": len(indices)*64 if arm != "direct" else 0,
            "artifact_bytes": output.stat().st_size, "artifact_sha256": sha(output)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("fixed", "conditioned", "direct"), required=True)
    parser.add_argument("--eta", choices=(0., 4.), type=float, required=True)
    parser.add_argument("--seed", choices=(17, 71), type=int, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.eta == 0 and args.arm != "conditioned":
        raise ValueError("eta0 is the conditioned-only preregistered ablation")
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    raw = args.teacher.read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid teacher")
    teacher = np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy()
    # This is an actual gate; no model-fit data is forwarded before it passes.
    qualification = verify(teacher)
    (args.output/"composition_qualification.json").write_text(json.dumps(qualification, indent=2)+"\n")
    images, observed, labels, order, mean = load_inputs(args.inputs)
    fit_indices = order[:512]
    parameters = model.initialize(args.arm, args.seed, teacher)
    records, optimizer_seconds = fit(parameters, observed[fit_indices], labels[fit_indices],
                                     images[fit_indices], mean, args.arm, args.eta)
    np.savez_compressed(args.output/"checkpoint.npz", **parameters, observed_fit_mean=mean)
    (args.output/"training_history.json").write_text(json.dumps(records, indent=2)+"\n")
    exports = {}
    for name in ("critic_fit", "validation"):
        lo, hi = SPLITS[name]
        exports[name] = export_split(parameters, args.arm, images, observed, labels, order[lo:hi], mean,
                                     args.output/f"{name}.npz")
    source_names = ("qvi_batch.py", "joint_model.py", "verify_joint_model.py", "train_qvi_study.py", "TRAINING_PROTOCOL.json")
    result = {"profile": "full-law-qvi-inpainting-token-study-v1", "arm": args.arm, "eta": args.eta,
              "seed": args.seed, "updates": 240, "model_fit_rows": 512,
              "training_forward_examples": 512*240,
              "training_qvi_tick_examples": 512*240*64 if args.arm != "direct" else 0,
              "parameter_count": sum(v.size for v in parameters.values()),
              "optimizer_seconds": optimizer_seconds, "exports": exports,
              "wall_seconds_before_manifest": time.perf_counter()-start,
              "checkpoint_sha256": sha(args.output/"checkpoint.npz"),
              "inputs_sha256": sha(args.inputs), "teacher_sha256": sha(args.teacher),
              "source_sha256": {name: sha(Path(__file__).with_name(name)) for name in source_names},
              "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
                              "cpu_count": os.cpu_count(), "affinity_count": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
                              "thread_variables": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
              "confirmation_forward_examples": 0, "confirmation_metrics_computed": False}
    (args.output/"run_summary.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
