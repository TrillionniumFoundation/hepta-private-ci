"""Create-only numerical evidence journal; no restart or authority semantics."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import time

import numpy as np


def json_ready(value):
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return {"diagnostic_nonfinite_fp64_le_hex": struct.pack("<d", value).hex()}
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_ready(item) for item in value]
    return value


def encode(value):
    return (json.dumps(json_ready(value), indent=2, allow_nan=False) + "\n").encode()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw, cost):
    began = time.perf_counter()
    with path.open("xb") as out:
        count = out.write(raw)
        cost["journal_bytes_written"] += count
        cost["journal_files_written"] += 1
        if count != len(raw):
            raise IOError("short_numerical_evidence_write")
        out.flush()
        os.fsync(out.fileno())
    cost["journal_write_seconds"] += time.perf_counter() - began


class StepJournal:
    def __init__(self, path, intent, cost):
        self.path, self.cost = Path(path), cost
        self.path.mkdir()
        raw = encode(intent)
        write_new(self.path / "INTENT.json", raw, cost)
        sync_directory(self.path)
        sync_directory(self.path.parent)
        self.intent_sha256 = hashlib.sha256(raw).hexdigest()
        self.completed = False

    def seal(self, record, arrays):
        if self.completed:
            raise RuntimeError("step_journal_one_shot")
        self.completed = True
        began = time.perf_counter()
        for value in arrays.values():
            if not isinstance(value, np.ndarray) or value.dtype.hasobject:
                raise ValueError("numeric_arrays_without_pickle")
        index = [{"key": key, "shape": list(value.shape), "dtype": str(value.dtype), "bytes": value.nbytes,
            "raw_sha256": hashlib.sha256(value.tobytes()).hexdigest()} for key, value in arrays.items()]
        metadata = encode({"schema": "hepta.TRAIN-step-evidence.v1", "record": record, "array_index": index})
        # Metadata is fully encoded before any result array or metadata file is written.
        buffer = io.BytesIO()
        np.savez_compressed(buffer, **arrays)
        payload = buffer.getvalue()
        self.cost["journal_encode_seconds"] += time.perf_counter() - began
        self.cost["journal_raw_array_bytes"] += sum(value.nbytes for value in arrays.values())
        write_new(self.path / "RECORD.json", metadata, self.cost)
        write_new(self.path / "ARRAYS.npz", payload, self.cost)
        members = {"INTENT.json": {"sha256": self.intent_sha256, "bytes": (self.path / "INTENT.json").stat().st_size},
            "RECORD.json": {"sha256": hashlib.sha256(metadata).hexdigest(), "bytes": len(metadata)},
            "ARRAYS.npz": {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}}
        manifest = encode({"members": members, "intent_sha256": self.intent_sha256,
            "seconds_before_manifest_persistence": time.perf_counter() - began})
        write_new(self.path / "MANIFEST.json", manifest, self.cost)
        sync_directory(self.path)
        started = time.perf_counter()
        for name, expected in members.items():
            actual = (self.path / name).read_bytes()
            self.cost["journal_readback_bytes"] += len(actual)
            self.cost["journal_readback_files"] += 1
            if len(actual) != expected["bytes"] or hashlib.sha256(actual).hexdigest() != expected["sha256"]:
                raise IOError("fresh_numerical_evidence_readback")
        if (self.path / "MANIFEST.json").read_bytes() != manifest:
            raise IOError("fresh_manifest_readback")
        self.cost["journal_readback_bytes"] += len(manifest)
        self.cost["journal_readback_files"] += 1
        self.cost["journal_readback_seconds"] += time.perf_counter() - started
        self.cost["journal_completed_checkpoints"] += 1
        return {"directory": self.path.name, "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "intent_sha256": self.intent_sha256, "numeric_array_bytes": sum(value.nbytes for value in arrays.values()),
            "seconds_including_manifest_persistence_and_readback": time.perf_counter() - began}
