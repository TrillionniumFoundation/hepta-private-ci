"""Frozen inputs, finite budgets and I/O; no numerical proposal or proof kernel."""
import hashlib
import json
import math
import os
import re
import struct
from fractions import Fraction as F
from pathlib import Path

TABLE_SHA256 = "536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79"
UPSTREAM = "951e6f06b6b5a0595a3714df7767426f8e71c546"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
PATHS = (tuple(range(26)) + (27, 26), (27, 26) + tuple(range(26)))
ANCHORS = tuple(F(-30) + F(15, 2) * k for k in range(9))
LP_Q_BITS = (4, 8, 12, 16, 20)
WEIGHT_BITS = 20
WEIGHT_MAX = 65536
CERT_Q = F((1 << 24) - 1, 1 << 24)
LP_SECONDS = 2.0
SEARCH_SECONDS = 180.0
LP_MAX_ITER = 20000
PRECISION = 192
TAYLOR_ORDER = 24
MAX_DOUBLINGS = 16
MAX_INTEGER_BITS = 1024
MAX_FRACTION_BITS = 16384
MAX_DEPTH = 7
MAX_GEOMETRIES = 264  # 255 dyadic nodes and nine predeclared point anchors.
MAX_MOMENTS = 20000
MAX_NORM_TERMS = 8_000_000
VERIFY_SECONDS = 600.0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ratio(value):
    value = F(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def create_json(path, value):
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def log_line(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def f32_values(encoded, shape):
    require(encoded["dtype"] == "ieee754-binary32-le" and encoded["shape"] == list(shape),
            "fixed binary32 shape/dtype differs")
    count = math.prod(shape)
    raw = encoded["hex"]
    require(len(raw) == count * 8 and re.fullmatch("[0-9a-f]+", raw) is not None,
            "invalid fixed binary32 bytes")
    values = []
    for (word,) in struct.iter_unpack("<I", bytes.fromhex(raw)):
        exponent, fraction = (word >> 23) & 255, word & ((1 << 23) - 1)
        require(exponent != 255, "nonfinite binary32 input")
        sign = -1 if word >> 31 else 1
        mantissa = fraction if exponent == 0 else fraction + (1 << 23)
        power = -149 if exponent == 0 else exponent - 150
        values.append(F(sign * mantissa * (1 << power)) if power >= 0
                      else F(sign * mantissa, 1 << -power))
    return values


def read_inputs(path):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == TABLE_SHA256, "TABLES SHA256 differs")
    document = json.loads(raw)
    require(document["schema"] == "hepta.hcsn.fixed-table-export.v1"
            and document["upstream_commit"] == UPSTREAM, "fixed table provenance differs")
    physical = {k: f32_values(v, ())[0] for k, v in document["physical"].items()}
    require(set(physical) == {"diffusion", "drive_limit", "dt", "dx", "reference", "top"},
            "physical fields differ")
    require(all(physical[k] > 0 for k in ("diffusion", "dt", "dx", "top"))
            and physical["drive_limit"] == 30, "invalid physical constants")
    flat = f32_values(document["features32"], (28, 3))
    features = [flat[3 * i:3 * i + 3] for i in range(28)]
    force = f32_values(document["force32"], (26,))
    reset = f32_values(document["reset32"], (26,))
    require(min(reset) >= 0 and sum(reset) == 1, "reset is not an exact probability vector")
    require(features[26] == features[27], "age feature equality differs")
    parents = {p["artifact"]: p for p in document["parents"]}
    expected = {f"{seed}_{family}.npz" for seed in SEEDS for family in ("frozen", "program16_11")}
    require(len(document["parents"]) == 12 and set(parents) == expected, "parent set differs")
    cells, dedup, recurrences = [], [], []
    for seed in SEEDS:
        left, right = (parents[f"{seed}_{family}.npz"] for family in ("frozen", "program16_11"))
        require(left["recurrent32"] == right["recurrent32"], "two families have different recurrence bits")
        encoded = left["recurrent32"]
        recurrence = f32_values(encoded, (8, 24))
        recurrences.append(encoded["hex"])
        dedup.append({"seed": seed, "artifacts": [left["artifact"], right["artifact"]],
                      "artifact_sha256": [left["artifact_sha256"], right["artifact_sha256"]],
                      "recurrence_sha256": hashlib.sha256(bytes.fromhex(encoded["hex"])).hexdigest()})
        for i in range(8):
            for j in range(8):
                require(i == j or (i == 7 and j in (0, 1))
                        or all(recurrence[24 * i + 3 * j + k] == 0 for k in range(3)),
                        "unexpected recurrent edge")
            weight = recurrence[24 * i + 3 * i:24 * i + 3 * i + 3]
            c = [sum(row[k] * weight[k] for k in range(3)) for row in features]
            cells.append({"id": f"{seed}_cell{i}", "seed": seed, "cell": i, "c": c,
                          "self_weight": [ratio(x) for x in weight]})
    require(len(set(recurrences)) == 6, "expected six distinct recurrence matrices")
    return physical, force, reset, cells, dedup
