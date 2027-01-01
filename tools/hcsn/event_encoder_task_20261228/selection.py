"""Consistency checks before test access, not authenticated compute history."""
import math
import numpy as np
import torch
from .models import Classifier
from .data import digest
from .shared import metrics, load_checkpoint, state_arrays, body_changes


def close_tree(actual, expected):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            close_tree(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            close_tree(a, b) for a, b in zip(actual, expected))
    if type(expected) in (int, float):
        return type(actual) in (int, float) and math.isfinite(actual) and math.isclose(
            actual, expected, rel_tol=1e-10, abs_tol=1e-10)
    return type(actual) is type(expected) and actual == expected


def validate_complete(record, directory, protocol, labels, subjects, manifest):
    arm, seed = record["arm"], record["seed"]
    expected_splits = {k: manifest["splits"][k] for k in ("train", "validation")}
    if record["used_splits"] != expected_splits or record.get("source_unchanged") is not True:
        raise ValueError("fit split or source completion gate differs")
    ridge = arm.endswith("ridge")
    count = len(protocol["ridge_lambdas"]) if ridge else protocol["optimizer"]["epochs"]
    candidates = record["candidates"]
    if len(candidates) != count or [r["index"] for r in candidates] != list(range(count)):
        raise ValueError("missing or reordered fitting candidates")
    batches = math.ceil(manifest["splits"]["train"]["shape"][0] / protocol["optimizer"]["batch_size"])
    steps = 0 if ridge else batches * count
    expected_work = {"optimizer_steps": steps, "optimizer_attempts": steps,
                     "readout_backward_steps": steps,
                     "body_backward_steps": 0 if arm in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge") else steps,
                     "linear_solves": count if ridge else 0,
                     "linear_solve_attempts": count if ridge else 0}
    if any(type(record.get(k)) is not int or record[k] != v for k, v in expected_work.items()):
        raise ValueError("completed fit does not meet its fixed work budget")
    for index, candidate in enumerate(candidates):
        artifact = candidate["checkpoint"]
        path = directory / f"candidate_{index:02d}.npz"
        if artifact["path"] != path.name or digest(path) != artifact["sha256"] or path.stat().st_size != artifact["bytes"]:
            raise ValueError("a fitting candidate checkpoint is absent or changed")
        if ridge:
            if candidate["lambda"] != protocol["ridge_lambdas"][index] or candidate["linear_solves"] != 1:
                raise ValueError("ridge candidate differs from protocol")
        elif candidate["epoch"] != index + 1 or candidate["cumulative_optimizer_steps"] != batches * (index + 1):
            raise ValueError("epoch budget differs from protocol")
    outputs = directory / "validation_outputs.npz"
    if digest(outputs) != record["validation_outputs_sha256"]:
        raise ValueError("validation arrays changed")
    with np.load(outputs, allow_pickle=False) as arrays:
        if not np.array_equal(arrays["validation_labels"], labels.cpu().numpy()) or not np.array_equal(arrays["validation_subjects"], subjects):
            raise ValueError("saved validation labels/subjects differ from declared data")
        for candidate in candidates:
            actual = metrics(torch.from_numpy(arrays[f"validation_logits_{candidate['index']}"]), labels, subjects)
            if not close_tree(candidate["validation"], actual):
                raise ValueError("candidate metric differs from saved logits")
        best_index = max(range(count), key=lambda i: (candidates[i]["validation"]["accuracy"],
                                                    -candidates[i]["validation"]["cross_entropy"], -i))
        if record["selected"]["candidate"] != best_index:
            raise ValueError("selected candidate violates validation-only ordering")
        selected = record["selected"]["checkpoint"]
        if selected != candidates[best_index].get("checkpoint") or selected["path"] != f"candidate_{best_index:02d}.npz":
            raise ValueError("selected artifact does not belong to selected candidate")
        logits = torch.from_numpy(arrays["selected_validation_logits"])
        if not np.allclose(logits.numpy(), arrays[f"validation_logits_{best_index}"], atol=2e-5, rtol=2e-4):
            raise ValueError("selected cold-consumer logits differ")
        calibration = [{"temperature": t, "validation": metrics(logits, labels, subjects, t)}
                       for t in protocol["temperature_grid"]]
        if not close_tree(record["calibration"], calibration):
            raise ValueError("temperature candidates differ from saved validation logits")
        chosen = min(calibration, key=lambda r: r["validation"]["cross_entropy"])["temperature"]
        if record["selected_temperature"] != chosen:
            raise ValueError("temperature selection violates the frozen grid")
    model = Classifier(arm, seed)
    if record["parameters"] != model.parameter_counts():
        raise ValueError("parameter counts differ from actual model")
    initial_receipt = record["initial_checkpoint"]
    if initial_receipt["path"] != "initial.npz":
        raise ValueError("initial artifact path differs")
    load_checkpoint(model, directory / "initial.npz", initial_receipt["sha256"])
    initial = state_arrays(model)
    for candidate in candidates:
        artifact = candidate["checkpoint"]
        load_checkpoint(model, directory / artifact["path"], artifact["sha256"])
    load_checkpoint(model, directory / selected["path"], selected["sha256"])
    if not close_tree(record["selected_body_changes"], body_changes(initial, model)):
        raise ValueError("claimed body changes differ from actual checkpoint tensors")
    return selected
