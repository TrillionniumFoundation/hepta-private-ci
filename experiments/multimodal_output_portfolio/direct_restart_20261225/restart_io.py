"""Full optimizer state, frozen data splits and retained direct pretraining cost."""
import json
import os
from pathlib import Path
import platform
import numpy as np
from frozen_direct import INITIAL, INPUT_SHA, model, sha, source_identity
from restart_core import HYPER, SHAPES, State, initialize, same_words, validate

PROFILE = "hepta.direct.explicit-zero-adam-restart240.v1"


def environment():
    return {"python": platform.python_version(), "numpy": np.__version__,
            "platform": platform.platform(), "machine": platform.machine(),
            "affinity_count": len(os.sched_getaffinity(0)),
            "thread_variables": {k: os.environ.get(k) for k in
                                 ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}}


def ensure_threads():
    if any(os.environ.get(k) != "1" for k in
           ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("Set the three BLAS/OpenMP thread variables to one before Python starts")


def identity(seed):
    if seed not in INITIAL:
        raise ValueError("Only original seeds 17 and 71 are registered")
    return {"profile": PROFILE, "seed": seed, "source": source_identity(),
            "inputs_sha256": INPUT_SHA, "original": INITIAL[seed],
            "hyperparameters": HYPER, "optimizer_initialization": "explicit_zero_first_and_second_moments",
            "original_optimizer_continuation": False, "original_updates": 240, "new_updates": 240}


def data(path, split):
    if split not in ("model_fit", "validation") or sha(path) != INPUT_SHA:
        raise ValueError("The frozen model-fit/validation data bytes are required")
    with np.load(path, allow_pickle=False) as a:
        pixels, labels, order = (a[k].copy() for k in ("pixels", "labels", "order"))
    if (pixels.shape != (1797, 64) or labels.shape != (1797,) or order.shape != (1797,)
            or order.dtype.kind not in "iu" or sorted(order.tolist()) != list(range(1797))
            or labels.dtype.kind not in "iu" or not np.isfinite(pixels).all()
            or np.any((pixels < 0) | (pixels > 16)) or np.any((labels < 0) | (labels > 9))):
        raise ValueError("Invalid original digit archive layout")
    fit = pixels[order[:512]].astype(np.float64) / 16.
    mean = np.where(model.VISIBLE, fit, 0.).mean(0)
    indices = order[:512] if split == "model_fit" else order[1024:1280]
    targets = pixels[indices].astype(np.float64) / 16.
    observed = np.where(model.VISIBLE, targets, 0.)
    return {"indices": indices, "targets": targets, "observed": observed,
            "labels": labels[indices], "mean": mean, "centered": observed - mean}


def original(seed, checkpoint, summary_path, mean):
    expected = INITIAL[seed]
    if sha(checkpoint) != expected["checkpoint"] or sha(summary_path) != expected["summary"]:
        raise ValueError("The original direct checkpoint or cost summary differs")
    summary = json.loads(Path(summary_path).read_text())
    if (summary["arm"] != "direct" or summary["eta"] != 4. or summary["seed"] != seed
            or summary["updates"] != 240 or summary["model_fit_rows"] != 512
            or summary["checkpoint_sha256"] != expected["checkpoint"]
            or summary["inputs_sha256"] != INPUT_SHA or summary["training_qvi_tick_examples"] != 0
            or summary["confirmation_forward_examples"] != 0 or summary["confirmation_metrics_computed"]):
        raise ValueError("Original direct training lineage differs")
    with np.load(checkpoint, allow_pickle=False) as a:
        if set(a.files) != set(SHAPES) | {"observed_fit_mean"}:
            raise ValueError("The original checkpoint must contain six parameters and its mean")
        if a["observed_fit_mean"].dtype != np.float64 or not same_words(a["observed_fit_mean"], mean):
            raise ValueError("Original fit normalizer differs")
        state = initialize({k: a[k].copy() for k in SHAPES})
    cost = {"original_checkpoint_sha256": expected["checkpoint"],
            "original_summary_sha256": expected["summary"], "updates": 240,
            "training_forward_examples": summary["training_forward_examples"],
            "optimizer_seconds": summary["optimizer_seconds"],
            "original_total_wall_seconds": summary["wall_seconds_before_manifest"],
            "original_training_qvi_tick_examples": 0, "counted_once_per_seed": True}
    return state, cost


def validate_history(history, step):
    if len(history) != step or [row["update"] for row in history] != list(range(1, step + 1)):
        raise ValueError("Every new accepted Adam update must be retained in order")
    for row in history:
        if (not all(np.isfinite(row[k]) for k in ("pre_update_loss", "gradient_norm", "gradient_scale",
                                                 "mean_correct_probability", "mean_image_mse"))
                or row["gradient_norm"] < 0 or not 0 <= row["gradient_scale"] <= 1):
            raise ValueError("Nonfinite or invalid full update history")


def save(path, state, mean, run_identity, history, seconds, provenance):
    validate(state)
    validate_history(history, state.step)
    if mean.shape != (64,) or mean.dtype != np.float64 or not np.isfinite(mean).all():
        raise ValueError("Original finite float64 mean required")
    if not np.isfinite(seconds) or seconds < 0:
        raise ValueError("Finite accumulated optimizer time required")
    arrays = {prefix + name: values[name] for prefix, values in
              (("p__", state.parameters), ("m__", state.first), ("v__", state.second)) for name in SHAPES}
    meta = {"schema": "hepta.direct-restart.checkpoint.v1", "identity": run_identity, "step": state.step,
            "history": history, "optimizer_seconds": seconds, "environment": environment(),
            "provenance": provenance}
    arrays.update(observed_fit_mean=mean, metadata=np.array(json.dumps(meta, sort_keys=True, allow_nan=False)))
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    return sha(path)


def load(path, digest, run_identity, *, numerical_resume=False):
    if sha(path) != digest:
        raise ValueError("Explicit complete checkpoint identity differs")
    expected = {prefix + name for prefix in ("p__", "m__", "v__") for name in SHAPES}
    with np.load(path, allow_pickle=False) as a:
        if set(a.files) != expected | {"observed_fit_mean", "metadata"} or a["metadata"].shape != ():
            raise ValueError("Complete six-parameter, twelve-moment checkpoint required")
        meta = json.loads(str(a["metadata"].item()))
        if meta["schema"] != "hepta.direct-restart.checkpoint.v1" or meta["identity"] != run_identity:
            raise ValueError("Checkpoint belongs to a different source, seed or restart")
        if numerical_resume and meta["environment"] != environment():
            raise ValueError("Cross-environment optimizer resume is not registered")
        state = State(*({name: a[prefix + name].copy() for name in SHAPES}
                        for prefix in ("p__", "m__", "v__")), meta["step"])
        mean = a["observed_fit_mean"].copy()
    validate(state)
    validate_history(meta["history"], state.step)
    if (mean.shape != (64,) or mean.dtype != np.float64 or not np.isfinite(mean).all()
            or not np.isfinite(meta["optimizer_seconds"]) or meta["optimizer_seconds"] < 0):
        raise ValueError("Invalid retained normalizer or optimizer time")
    return state, mean, meta
