"""Read-only artifact access for independent review."""

import hashlib
import json
from pathlib import Path

from review_math import require


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def pinned(path, expected):
    require(sha(path) == expected, "external pin differs: " + str(path))
    return read(path)


def check_files(root, records):
    require(len({row["path"] for row in records}) == len(records), "unique file list")
    for record in records:
        path = (root / record["path"]).resolve()
        require(path.is_relative_to(root.resolve()), "artifact path outside root")
        require(
            path.stat().st_size == record["bytes"] and sha(path) == record["sha256"],
            "artifact bytes differ",
        )


def compact(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def identity(value):
    return hashlib.sha256(compact(value)).hexdigest()
