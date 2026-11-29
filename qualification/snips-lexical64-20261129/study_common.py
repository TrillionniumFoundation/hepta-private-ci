"""Immutable data derivation, feature map, and common measurements."""
import hashlib
import json
import math
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
PROTOCOL_SHA256 = "49f78527c7d8b9ff4496d43e0461f4e75e18ada7760a979bf884d51d8a111475"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def elapsed(start):
    return {"wall_ns": time.perf_counter_ns() - start[0], "cpu_ns": time.process_time_ns() - start[1]}


def protocol():
    raw = (ROOT / "PROTOCOL.json").read_bytes()
    if sha(raw) != PROTOCOL_SHA256:
        raise ValueError("frozen protocol changed")
    config = json.loads(raw)
    if sha((ROOT / "DATA_MANIFEST.json").read_bytes()) != config["data_manifest_sha256"]:
        raise ValueError("frozen data manifest changed")
    pins = json.loads((ROOT / "HARNESS_MANIFEST.json").read_bytes())
    for item in pins["files"]:
        if sha((ROOT / item["path"]).read_bytes()) != item["sha256"]:
            raise ValueError("frozen harness changed: " + item["path"])
    return config, sha((ROOT / "HARNESS_MANIFEST.json").read_bytes())


def load_rows(config):
    groups = {"train": defaultdict(list), "validation": defaultdict(list)}
    source_manifest = json.loads((ROOT / "DATA_MANIFEST.json").read_bytes())
    for entry in source_manifest["files"]:
        raw = (ROOT / "raw" / entry["path"]).read_bytes()
        git = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if sha(raw) != entry["sha256"] or git != entry["git_blob"] or len(raw) != entry["bytes"]:
            raise ValueError("raw integrity mismatch: " + entry["path"])
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            if git != "5edfe98915eec8b920c120e6396e93c81ff39556":
                raise
            decoded = raw.decode("utf-8", "surrogatepass").encode("utf-16-le", "surrogatepass").decode("utf-16-le")
        label = Path(entry["path"]).parent.name
        split = "train" if Path(entry["path"]).name.startswith("train_") else "validation"
        parsed = json.loads(decoded)
        if list(parsed) != [label] or len(parsed[label]) != entry["row_count"]:
            raise ValueError("unexpected source schema or count")
        for index, sample in enumerate(parsed[label]):
            parts = sample["data"]
            if not all(isinstance(p, dict) and isinstance(p.get("text"), str) for p in parts):
                raise ValueError("invalid text parts")
            text = "".join(p["text"] for p in parts)
            norm = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
            groups[split][norm].append({
                "source_id": f"{entry['path']}#{index:06d}", "split": split, "label": label,
                "text": text, "normalized_text": norm, "text_sha256": sha(text.encode()),
                "normalized_sha256": sha(norm.encode()),
            })
    training, holdout = [], []
    for key, rows in sorted(groups["train"].items()):
        if key and len({row["label"] for row in rows}) == 1:
            training.append(min(rows, key=lambda row: row["source_id"]))
    for key, rows in sorted(groups["validation"].items()):
        if key and key not in groups["train"] and len({row["label"] for row in rows}) == 1:
            holdout.append(min(rows, key=lambda row: row["source_id"]))
    dev_ids = set()
    for label in config["labels"]:
        rows = [row for row in training if row["label"] == label]
        rows.sort(key=lambda row: (sha((config["seed_domain"] + ":dev:" + row["normalized_text"]).encode()), row["source_id"]))
        dev_ids.update(row["source_id"] for row in rows[:math.floor(len(rows) * 0.2)])
    rows = [dict(row, role="dev" if row["source_id"] in dev_ids else "fit") for row in training]
    rows.extend(dict(row, role="holdout") for row in holdout)
    rows.sort(key=lambda row: row["source_id"])
    encoded = b"".join(json_bytes(row) for row in rows)
    if sha(encoded) != config["derived_rows_sha256"]:
        raise ValueError("derived input differs from preregistered stream")
    return rows


def features(rows, config):
    result = np.zeros((len(rows), 64), dtype=np.float64)
    prefix = (config["seed_domain"] + "\0").encode()
    for index, row in enumerate(rows):
        text = row["normalized_text"]
        vector = result[index]
        for token in re.findall(r"\w+", text, flags=re.UNICODE):
            digest = hashlib.sha256(prefix + b"w\0" + token.encode()).digest()
            vector[int.from_bytes(digest[:8], "big") % 32] += 1.0 if digest[8] & 1 == 0 else -1.0
        padded = "^" + text + "$"
        for width in (3, 4):
            domain = prefix + f"c{width}\0".encode()
            for offset in range(len(padded) - width + 1):
                digest = hashlib.sha256(domain + padded[offset:offset + width].encode()).digest()
                vector[32 + int.from_bytes(digest[:8], "big") % 31] += 1.0 if digest[8] & 1 == 0 else -1.0
        for channel in (vector[:32], vector[32:63]):
            norm = np.linalg.norm(channel)
            if norm:
                channel /= norm
        vector[63] = 1.0
        vector /= np.linalg.norm(vector)
    if not np.isfinite(result).all() or np.max(np.abs(result)) > 1.0:
        raise ValueError("invalid fixed features")
    result.flags.writeable = False
    labels = np.array([config["labels"].index(row["label"]) for row in rows], dtype=np.int64)
    targets = np.eye(7, dtype=np.float64)[labels]
    roles = np.array([row["role"] for row in rows])
    identities = [hashlib.sha256((row["source_id"] + "\0" + row["normalized_sha256"]).encode()).digest() for row in rows]
    return result, targets, labels, roles, identities


def metrics(scores, targets):
    if not np.isfinite(scores).all():
        raise ValueError("nonfinite predictions")
    true, pred = targets.argmax(axis=1), scores.argmax(axis=1)
    confusion = np.zeros((7, 7), dtype=np.int64)
    np.add.at(confusion, (true, pred), 1)
    f1 = []
    for index in range(7):
        denominator = confusion[index].sum() + confusion[:, index].sum()
        f1.append(float(2 * confusion[index, index] / denominator) if denominator else 0.0)
    return {
        "mse": float(np.mean(np.sum((scores - targets) ** 2, axis=1))),
        "accuracy": float(np.mean(pred == true)), "macro_f1": float(np.mean(f1)),
        "confusion": confusion.tolist(), "examples": len(true),
    }


def check_weights(weights, bound=8.0):
    if not np.isfinite(weights).all() or np.max(np.abs(weights)) > bound:
        raise ValueError("nonfinite or out-of-bounds weights")


def normal_diagnostics(weights, gram, cross, prior):
    system = gram + prior * np.eye(64)
    eigenvalues = np.linalg.eigvalsh(system)
    residual = np.linalg.norm(system @ weights.T - cross) / max(np.linalg.norm(cross), np.finfo(float).tiny)
    condition = eigenvalues[-1] / eigenvalues[0]
    return {
        "system_min_eigenvalue": float(eigenvalues[0]), "system_condition": float(condition),
        "relative_normal_residual": float(residual), "max_abs_weight": float(np.max(np.abs(weights))),
        "system_gate": bool(eigenvalues[0] > 0 and condition <= 1e8),
        "residual_gate": bool(residual <= 1e-10),
    }
