"""Pinned retained inputs and append-only evidence; no study code is imported."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def relative(value):
    require(type(value) is str and value, "relative artifact name")
    path = PurePosixPath(value)
    require(
        not path.is_absolute() and ".." not in path.parts and str(path) == value,
        "canonical relative artifact name",
    )
    return path


def entries(rows):
    require(type(rows) is list, "manifest rows")
    result = {}
    for row in rows:
        require(
            type(row) is dict and set(row) == {"path", "bytes", "sha256"}, "file row"
        )
        name = str(relative(row["path"]))
        require(name not in result, "duplicate manifest path")
        require(type(row["bytes"]) is int and row["bytes"] >= 0, "file byte length")
        require(
            type(row["sha256"]) is str
            and len(row["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in row["sha256"]),
            "file digest",
        )
        result[name] = row
    return result


class CapturedInputs:
    """Snapshot exactly consumed inputs, then re-read every original on finalization."""

    def __init__(self, output):
        self.root = Path(output) / "INPUTS"
        self.root.mkdir(exist_ok=False)
        self.records = {}
        self.cost = {
            "read_operations": 0,
            "bytes_read_and_hashed": 0,
            "postcheck_files": 0,
        }

    def read(self, path, expected, label, size=None):
        path, name = Path(path).resolve(), str(relative(label))
        raw = path.read_bytes()
        self.cost["read_operations"] += 1
        self.cost["bytes_read_and_hashed"] += len(raw)
        require(
            sha(raw) == expected and (size is None or len(raw) == size),
            "pinned bytes: " + str(path),
        )
        row = {"original_path": str(path), "bytes": len(raw), "sha256": expected}
        if name in self.records:
            require(self.records[name] == row, "snapshot alias identity")
        else:
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            self.records[name] = row
        return raw

    def file_row(self, root, row, prefix):
        name = str(relative(row["path"]))
        return self.read(
            Path(root) / name, row["sha256"], prefix + "/" + name, row["bytes"]
        )

    def verify(self):
        errors = []
        for name, row in self.records.items():
            try:
                raw = Path(row["original_path"]).read_bytes()
                self.cost["read_operations"] += 1
                self.cost["bytes_read_and_hashed"] += len(raw)
                require(
                    len(raw) == row["bytes"] and sha(raw) == row["sha256"],
                    "input changed",
                )
                snapshot = (self.root / name).read_bytes()
                self.cost["read_operations"] += 1
                self.cost["bytes_read_and_hashed"] += len(snapshot)
                require(raw == snapshot, "snapshot differs")
                self.cost["postcheck_files"] += 1
            except BaseException as exc:  # noqa: BLE001 -- report every finalization failure.
                errors.append({"input": name, "error": f"{type(exc).__name__}: {exc}"})
        return errors

    def manifest(self):
        return {"files": self.records, "cost": self.cost}
