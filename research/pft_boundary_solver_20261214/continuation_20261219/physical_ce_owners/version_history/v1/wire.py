"""Bounded immutable application messages for a two-owner scalar CE solve."""

import hashlib
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE_FILES = ("wire.py", "owner_worker.py", "prepare_problem.py",
                "coordinator.py", "build_colab_task.py", "PROTOCOL.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def pin(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value),
            "invalid SHA256 identity")
    return value


def regular_bytes(path, limit):
    path = Path(path)
    require(path.is_absolute(), "absolute path required")
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink path refused")
    require(path.is_file(), "regular file required")
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    require(len(value) <= limit, "file exceeds admitted size")
    return value


def write_new(path, value):
    with Path(path).open("xb") as stream:
        stream.write(value)


def read_json(path, limit=1048576):
    return json.loads(regular_bytes(path, limit))


def freeze(expected):
    raw = regular_bytes(HERE / "SOURCE_FREEZE.json", 16384)
    require(digest(raw) == pin(expected), "source freeze mismatch")
    value = json.loads(raw)
    require(value["schema"] == "pft.physical-ce.source-freeze.v1"
            and set(value["files"]) == set(SOURCE_FILES), "source freeze schema mismatch")
    for name, expected_file in value["files"].items():
        require(digest(regular_bytes(HERE / name, 262144)) == pin(expected_file),
                "source bytes changed: " + name)
    return value


def request_value(raw):
    require(len(raw) <= 32768, "request too large")
    value = json.loads(raw)
    require(set(value) == {"schema", "run_id", "round", "alpha_hex", "problem_sha256",
                          "context_sha256", "source_freeze_sha256", "packets"}, "request schema mismatch")
    require(value["schema"] == "pft.physical-ce.request.v1", "request version mismatch")
    require(isinstance(value["run_id"], str) and re.fullmatch("[A-Za-z0-9_-]{1,96}", value["run_id"]),
            "invalid run identity")
    require(type(value["round"]) is int and 0 <= value["round"] <= 66, "invalid round")
    alpha = float.fromhex(value["alpha_hex"])
    require(math.isfinite(alpha) and 0 <= alpha <= 1 and alpha.hex() == value["alpha_hex"],
            "invalid canonical alpha")
    for key in ("problem_sha256", "context_sha256", "source_freeze_sha256"):
        pin(value[key])
    require(set(value["packets"]) == {"0", "1"}, "exactly two owner identities required")
    for item in value["packets"].values():
        pin(item["sha256"])
        require(type(item["bytes"]) is int and 0 < item["bytes"] <= 16777216, "invalid packet extent")
    return value
