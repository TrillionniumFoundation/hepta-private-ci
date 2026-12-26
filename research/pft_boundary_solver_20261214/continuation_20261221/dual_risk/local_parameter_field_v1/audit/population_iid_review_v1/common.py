"""Small independent-audit IO and check ledger."""
import hashlib
import json
import math
from pathlib import Path


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    def reject(value):
        raise ValueError("nonfinite JSON constant: "+value)
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject)


def hex_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, passed, detail=None):
        item = {"name": name, "passed": bool(passed)}
        if detail is not None:
            item["detail"] = detail
        self.items.append(item)

    def close(self, name, actual, expected):
        self.add(name, math.isfinite(float(actual)) and math.isfinite(float(expected))
                 and math.isclose(float(actual), float(expected), rel_tol=2e-13, abs_tol=1e-14),
                 {"actual": float(actual), "recomputed": float(expected)})
