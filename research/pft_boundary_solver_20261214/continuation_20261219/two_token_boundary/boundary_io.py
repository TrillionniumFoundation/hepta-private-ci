"""Create-only bounded artifacts; full weights are never accepted for output."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    if isinstance(value, dict):
        return {key: finite_json(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [finite_json(item) for item in value]
    return value


def tree_bytes(root):
    root = Path(root)
    total = 0
    for path in root.rglob("*"):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "regular output entries required")
        if path.is_file():
            total += path.stat().st_size
    return total


class Writer:
    def __init__(self, root, relative_root, maximum_bytes, maximum_file_bytes, *, include_subdirectories=True):
        self.root, self.relative_root = Path(root), Path(relative_root)
        require(self.root.is_dir() and not self.root.is_symlink(), "existing regular artifact directory required")
        self.maximum_bytes, self.maximum_file_bytes = maximum_bytes, maximum_file_bytes
        self.include_subdirectories = include_subdirectories
        self.cost = {"writes_started": 0, "writes_completed": 0, "bytes_written": 0,
                     "wall_seconds": 0.0, "cpu_seconds": 0.0}

    def _write(self, filename, raw):
        require(filename == Path(filename).name and filename not in {"", ".", ".."}, "flat artifact name required")
        current = tree_bytes(self.root) if self.include_subdirectories else sum(
            item.stat().st_size for item in self.root.iterdir() if item.is_file())
        require(len(raw) <= self.maximum_file_bytes and current + len(raw) <= self.maximum_bytes,
                "registered artifact budget exceeded before write")
        path = self.root / filename
        self.cost["writes_started"] += 1
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        actual = path.read_bytes()
        require(actual == raw, "exact artifact byte readback differs")
        self.cost["writes_completed"] += 1
        self.cost["bytes_written"] += len(raw)
        return {"filename": path.relative_to(self.relative_root).as_posix(), "file_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(), "exact_byte_readback_verified": True}

    def json(self, filename, value):
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            raw = (json.dumps(finite_json(value), ensure_ascii=False, sort_keys=True,
                              indent=2, allow_nan=False) + "\n").encode()
            return self._write(filename, raw)
        finally:
            self.cost["wall_seconds"] += time.perf_counter() - wall
            self.cost["cpu_seconds"] += time.process_time() - cpu

    def arrays(self, filename, arrays):
        import numpy as np
        wall, cpu = time.perf_counter(), time.process_time()
        try:
            require(arrays and all(isinstance(value, np.ndarray) and not value.dtype.hasobject
                                  for value in arrays.values()), "numeric arrays required")
            # Every allowed object is a small observation or a two-row update.
            require(all(value.nbytes <= self.maximum_file_bytes for value in arrays.values()),
                    "full parameter/head arrays cannot fit registered artifact cap")
            buffer = io.BytesIO()
            np.savez(buffer, **arrays)
            raw = buffer.getvalue()
            with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
                require(set(archive.files) == set(arrays), "NPZ key readback differs")
                for key, expected in arrays.items():
                    observed = archive[key]
                    require(observed.shape == expected.shape and observed.dtype == expected.dtype and
                            observed.tobytes() == expected.tobytes(), "NPZ word readback differs: " + key)
            record = self._write(filename, raw)
            record["arrays"] = {key: {"shape": list(value.shape), "dtype": str(value.dtype),
                                      "bytes": value.nbytes,
                                      "raw_bytes_sha256": hashlib.sha256(value.tobytes()).hexdigest()}
                                for key, value in arrays.items()}
            record["exact_array_word_readback_verified"] = True
            return record
        finally:
            self.cost["wall_seconds"] += time.perf_counter() - wall
            self.cost["cpu_seconds"] += time.process_time() - cpu
