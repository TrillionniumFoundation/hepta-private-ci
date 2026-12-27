"""Describe actual stored-word changes in the rejected Q147 candidate.

This reads a pinned private evidence archive; it does not execute the model.
"""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile


PINS = {
    "candidate": ("v2/output/CANDIDATE_FROZEN.safetensors", "a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f"),
    "BP4": ("v2/output/FALLBACK_BP4.safetensors", "1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134"),
}


def decode(raw, expected):
    if len(raw) != 17592 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("CHECKPOINT_IDENTITY")
    size = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8:8 + size])
    body = raw[8 + size:]
    values, words = {}, {}
    expected_shapes = {"network.w1": [48, 85], "network.b1": [48], "network.w2": [4, 48], "network.b2": [4]}
    if set(header) != set(expected_shapes):
        raise ValueError("TENSOR_NAMES")
    for name, shape in expected_shapes.items():
        item = header[name]
        lo, hi = item["data_offsets"]
        count = math.prod(shape)
        if item["shape"] != shape or item["dtype"] != "F32" or hi - lo != 4 * count or not 0 <= lo < hi <= len(body):
            raise ValueError("TENSOR_LAYOUT")
        values[name] = struct.unpack("<" + str(count) + "f", body[lo:hi])
        words[name] = struct.unpack("<" + str(count) + "I", body[lo:hi])
        if not all(map(math.isfinite, values[name])):
            raise ValueError("NONFINITE")
    return values, words


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    models = {}
    with zipfile.ZipFile(args.archive) as archive:
        for label, (name, pin) in PINS.items():
            models[label] = decode(archive.read(name), pin)
    candidate, cwords = models["candidate"]
    prior, pwords = models["BP4"]
    for name in ("network.w1", "network.b1"):
        if cwords[name] != pwords[name]:
            raise ValueError("FROZEN_BODY_CHANGED")
    rows = {}
    for row, label in enumerate(("WAIT", "READ", "REPAIR", "Belief")):
        start = 48 * row
        c = candidate["network.w2"][start:start + 48] + (candidate["network.b2"][row],)
        p = prior["network.w2"][start:start + 48] + (prior["network.b2"][row],)
        cw = cwords["network.w2"][start:start + 48] + (cwords["network.b2"][row],)
        pw = pwords["network.w2"][start:start + 48] + (pwords["network.b2"][row],)
        delta = [Fraction(x) - Fraction(y) for x, y in zip(c, p)]
        squared = sum((x * x for x in delta), Fraction(0))
        rows[label] = {"changed_words": sum(x != y for x, y in zip(cw, pw)), "nonzero_real_differences": sum(x != 0 for x in delta), "delta_squared_exact": str(squared), "delta_l2": math.sqrt(float(squared)), "maximum_absolute_change": float(max(map(abs, delta)))}
    if rows["Belief"]["changed_words"]:
        raise ValueError("FIXED_BELIEF_CHANGED")
    result = {"schema": "hepta.q147.stored-word-diff.v1", "inputs": {k: {"archive_entry": p, "sha256": h} for k, (p, h) in PINS.items()}, "rows": rows, "frozen_body_words": 4128, "body_bit_equal": True, "Belief49_bit_equal": True, "full_parameter_words": 4324, "total_changed_words": sum(v["changed_words"] for v in rows.values()), "new_forward_calls": 0, "new_DP_calls": 0, "new_solver_calls": 0, "scope": "Posthoc stored F32 word differences relative to BP4; no new quality or feasibility experiment."}
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
