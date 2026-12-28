"""Operation accounting and atomic raw-artifact persistence."""

from contextlib import contextmanager
import hashlib
import json
import time

import numpy as np


class Ledger:
    def __init__(self):
        self.started = time.perf_counter()
        self.counts = {}
        self.seconds = {}

    def count(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + int(amount)

    def add_time(self, name, seconds):
        self.seconds[name] = self.seconds.get(name, 0.0) + seconds

    @contextmanager
    def measure(self, name):
        started = time.perf_counter()
        try:
            yield
        finally:
            self.add_time(name, time.perf_counter() - started)

    def snapshot(self):
        wall = time.perf_counter() - self.started
        return {"counts": dict(self.counts), "phase_seconds": dict(self.seconds),
                "elapsed_seconds": wall,
                "unclassified_seconds": wall - sum(self.seconds.values())}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def save_case(directory, record, arrays, ledger):
    with ledger.measure("artifact_io"):
        ledger.count("atomic_array_saves")
        temporary = directory / "arrays.npz.tmp"
        with temporary.open("wb") as handle:
            np.savez_compressed(handle, **arrays)
        temporary.replace(directory / "arrays.npz")
        record["arrays_sha256"] = digest(directory / "arrays.npz")
        record["ledger_before_summary_write"] = ledger.snapshot()
        ledger.count("atomic_json_saves")
        atomic_json(directory / "summary.json", record)


def pinv(matrix, relative_threshold):
    left, singular, right = np.linalg.svd(matrix, full_matrices=False)
    threshold = relative_threshold * singular[0] if singular.size else 0.0
    keep = singular > threshold
    reciprocal = np.zeros_like(singular)
    reciprocal[keep] = 1 / singular[keep]
    inverse = (right.T * reciprocal) @ left.T
    rank = int(keep.sum())
    condition = float(singular[0] / singular[rank - 1]) if rank else None
    return inverse, {"singular_values": singular.tolist(), "rank": rank,
                     "absolute_rank_threshold": float(threshold),
                     "condition_number_retained": condition}
