"""Frozen model-fit/validation access; no confirmation scoring entry point."""
from pathlib import Path
import numpy as np

import controlled_qvi as model
from qualification_support import TEACHER_SHA
from training_checkpoint import sha

INPUT_SHA = "da44c1aef01f0c1461c572e634a1a13dc798b0384eefb03e1511e4ff6773a40f"
SPLITS = {"model_fit": (0, 512), "validation": (1024, 1280)}
SOURCE_FILES = ("physics.py", "controlled_qvi.py", "controlled_objective.py", "controlled_adjoint.py",
                "controlled_inference.py", "static_training.py", "training_checkpoint.py", "study_data.py",
                "train_controlled_study.py", "controlled_validation.py", "evaluate_controlled_study.py",
                "verify_controlled_training.py", "CONTROLLED_TRAINING_PROTOCOL.json")


def load_split(path, split):
    if split not in SPLITS:
        raise ValueError("only model_fit and validation are admitted by this study entry point")
    if sha(path) != INPUT_SHA:
        raise ValueError("dataset bytes differ from the frozen archive")
    with np.load(path, allow_pickle=False) as archive:
        order = archive["order"].copy()
        if (order.shape != (1797,) or order.dtype.kind not in "iu"
                or sorted(order.tolist()) != list(range(1797))):
            raise ValueError("invalid frozen split permutation")
        start, stop = SPLITS[split]
        indices = order[start:stop]
        pixels = archive["pixels"]
        labels = archive["labels"]
        if pixels.shape != (1797, 64) or labels.shape != (1797,):
            raise ValueError("invalid data archive layout")
        fit_pixels = pixels[order[:512]].astype(np.float64)
        images = pixels[indices].astype(np.float64)/16
        selected_labels = labels[indices].copy()
    if (not np.isfinite(fit_pixels).all() or np.any(fit_pixels < 0) or np.any(fit_pixels > 16)
            or not np.isfinite(images).all() or np.any(images < 0) or np.any(images > 1)
            or selected_labels.dtype.kind not in "iu" or np.any(selected_labels < 0)
            or np.any(selected_labels >= 10)):
        raise ValueError("invalid admitted dataset values")
    mean = np.where(model.VISIBLE, fit_pixels.mean(axis=0)/16, 0.)
    observed = np.where(model.VISIBLE, images, 0.)
    return {"observed": observed, "labels": selected_labels, "targets": images,
            "indices": indices, "mean": mean}


def teacher_body(path):
    raw = Path(path).read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001" or sha(path) != TEACHER_SHA:
        raise ValueError("pinned original teacher identity differs")
    return np.frombuffer(raw, dtype="<f8", count=76, offset=198).copy()


def source_identity():
    base = Path(__file__).parent
    identities = {name: sha(base/name) for name in SOURCE_FILES}
    identities["../hepta_initial_state_20261225/qvi_batch.py"] = sha(
        base.parent/"hepta_initial_state_20261225"/"qvi_batch.py")
    return identities


def run_identity(arm, seed):
    return {"profile": "hepta.controlled-qvi.root-training.v1", "arm": arm, "seed": seed,
            "inputs_sha256": INPUT_SHA, "teacher_sha256": TEACHER_SHA,
            "source_sha256": source_identity(), "model_fit_rows": 512, "final_step": 240}
