"""Identity, synchronized timing, metrics and split handling for HAR."""

import contextlib
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds):
        self.started = time.perf_counter()
        self.seconds = seconds

    def elapsed(self):
        return time.perf_counter() - self.started

    def check(self):
        if self.elapsed() >= self.seconds:
            raise BudgetExceeded("shared seed science budget exhausted")


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_sources(protocol_path, protocol):
    path = protocol_path.parent / protocol["source_manifest"]
    manifest = json.loads(path.read_text())
    for entry in manifest["files"]:
        if file_hash(protocol_path.parent / entry["path"]) != entry["sha256"]:
            raise ValueError("frozen source hash mismatch: " + entry["path"])
    return file_hash(path)


def save_json(path, value):
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def save_npz(path, **arrays):
    temporary = Path(str(path) + ".tmp")
    with temporary.open("wb") as stream:
        np.savez_compressed(stream, **arrays)
    temporary.replace(path)


@contextlib.contextmanager
def timed(ledger, phase):
    torch.cuda.synchronize()
    started = time.perf_counter()
    try:
        yield
    finally:
        torch.cuda.synchronize()
        ledger["seconds"][phase] = ledger["seconds"].get(phase, 0.0) + time.perf_counter() - started


def new_ledger():
    return {"seconds": {}, "counts": {}}


def increment(ledger, key, value=1):
    ledger["counts"][key] = ledger["counts"].get(key, 0) + int(value)


def fingerprint(model):
    digest = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        if not name.startswith("readout."):
            digest.update(name.encode())
            digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def metrics(logits, labels):
    scores = np.asarray(logits, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    if scores.shape != (len(labels), 6) or not np.isfinite(scores).all():
        raise ArithmeticError("nonfinite or malformed classifier scores")
    shifted = scores - scores.max(1, keepdims=True)
    ce = np.mean(np.log(np.exp(shifted).sum(1)) - shifted[np.arange(len(labels)), labels])
    predicted = scores.argmax(1)
    confusion = np.bincount(6 * labels + predicted, minlength=36).reshape(6, 6)
    denominator = confusion.sum(0) + confusion.sum(1)
    f1 = np.divide(2 * np.diag(confusion), denominator, out=np.zeros(6), where=denominator > 0)
    return {"cross_entropy": float(ce), "accuracy": float(np.mean(predicted == labels)),
            "macro_f1": float(f1.mean()), "per_class_f1": f1.tolist(),
            "confusion": confusion.tolist(), "examples": len(labels)}


def selection_key(record):
    return (-record["macro_f1"], record["cross_entropy"])


def predict(model, inputs, batch_size, budget, ledger, prefix, features=False):
    model.eval()
    outputs = []
    with torch.no_grad():
        for offset in range(0, len(inputs), batch_size):
            budget.check()
            batch = inputs[offset:offset + batch_size]
            output = model.features(batch) if features else model(batch)
            outputs.append(output.detach().cpu().numpy())
            increment(ledger, prefix + "_forward_calls")
            increment(ledger, prefix + "_examples", len(batch))
    return np.concatenate(outputs)


def load_train_validation(package, specification, device):
    if file_hash(package) != specification["sha256"]:
        raise ValueError("dataset package hash mismatch")
    with np.load(package, allow_pickle=False) as archive:
        subjects = archive["subject_train"]
        test_subjects = archive["subject_test"]
        signals, labels = archive["signals_train"], archive["y_train"]
    train = np.flatnonzero(np.isin(subjects, specification["training_subject_ids"]))
    validation = np.flatnonzero(np.isin(subjects, specification["validation_subject_ids"]))
    expected = specification["subset_counts"]
    if ([len(train), len(validation), len(test_subjects)] != expected
            or len(train) + len(validation) != len(subjects)
            or set(np.unique(test_subjects)) != set(specification["test_subject_ids"])
            or set(np.unique(subjects[train])) != set(specification["training_subject_ids"])
            or set(np.unique(subjects[validation])) != set(specification["validation_subject_ids"])
            or np.intersect1d(train, validation).size):
        raise ValueError("frozen subject split mismatch")
    mean = signals[train].mean(axis=(0, 1), dtype=np.float64)
    std = signals[train].std(axis=(0, 1), dtype=np.float64, ddof=0)
    scale = np.maximum(std, specification["normalization"]["std_floor"])
    normalized = ((signals.astype(np.float64) - mean) / scale).astype(np.float32)
    if not np.isfinite(normalized).all():
        raise ArithmeticError("nonfinite normalized training/validation signals")
    arrays = {"train_x": torch.tensor(normalized[train], device=device),
              "train_y": torch.tensor(labels[train], dtype=torch.long, device=device),
              "validation_x": torch.tensor(normalized[validation], device=device),
              "validation_y": labels[validation].copy(), "mean": mean, "scale": scale,
              "package": Path(package), "test_count": expected[2]}
    record = {"mean": mean.tolist(), "raw_std": std.tolist(), "scale": scale.tolist(),
              "training_indices": train.tolist(), "validation_indices": validation.tolist(),
              "training_subject_ids": sorted(np.unique(subjects[train]).tolist()),
              "validation_subject_ids": sorted(np.unique(subjects[validation]).tolist()),
              "training_label_counts": np.bincount(labels[train], minlength=6).tolist(),
              "validation_label_counts": np.bincount(labels[validation], minlength=6).tolist()}
    return arrays, record


def load_test(data, device):
    """Called only after a model's full declared validation selection."""
    with np.load(data["package"], allow_pickle=False) as archive:
        signals, labels, subjects = archive["signals_test"], archive["y_test"], archive["subject_test"]
    normalized = ((signals.astype(np.float64) - data["mean"]) / data["scale"]).astype(np.float32)
    if len(labels) != data["test_count"] or not np.isfinite(normalized).all():
        raise ValueError("invalid test array")
    return torch.tensor(normalized, device=device), labels, subjects
