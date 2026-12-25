"""Inspect the exact small HeptaTrader adapter; never load executable pickle.

Statistics describe stored factors and unscaled B @ A. They do not establish
causal salience, effective model rank, the adapter scale, or trading quality.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


def digest(body):
    return hashlib.sha256(body).hexdigest()


def load(path, expected):
    body = Path(path).read_bytes()
    if len(body) < 10 or len(body) > 1 << 20 or digest(body) != expected:
        raise ValueError("small adapter identity differs")
    length = struct.unpack("<Q", body[:8])[0]
    if length > 65536 or length + 8 > len(body):
        raise ValueError("safetensors header length")
    header = json.loads(body[8:8 + length])
    arrays, intervals = {}, []
    for name, item in header.items():
        if name == "__metadata__":
            continue
        shape, interval = item["shape"], item["data_offsets"]
        if (item["dtype"] != "F32" or len(shape) != 2 or
                any(type(n) is not int or n <= 0 for n in shape) or len(interval) != 2):
            raise ValueError("expected finite two-dimensional F32 factors")
        first, last = interval
        if (type(first) is not int or type(last) is not int or first < 0 or last < first or
                last - first != 4 * shape[0] * shape[1] or last > len(body) - length - 8):
            raise ValueError("tensor byte extent")
        arrays[name] = np.frombuffer(body, dtype="<f4", count=shape[0] * shape[1],
                                     offset=8 + length + first).reshape(shape)
        if not np.isfinite(arrays[name]).all():
            raise ValueError("nonfinite adapter parameter")
        intervals.append((first, last))
    intervals.sort()
    if (not intervals or intervals[0][0] != 0 or intervals[-1][1] != len(body) - length - 8
            or any(a[1] != b[0] for a, b in zip(intervals, intervals[1:]))):
        raise ValueError("tensor inventory has gaps or overlaps")
    return body, arrays


def describe(path, expected, parent_path=None, parent_sha=None):
    body, arrays = load(path, expected)
    parent = load(parent_path, parent_sha)[1] if parent_path is not None else None
    tensors, operators = {}, {}
    for name, raw in sorted(arrays.items()):
        value = raw.astype(np.float64)
        tensors[name] = {"shape": list(value.shape), "stored_values": value.size,
                         "sha256": digest(raw.tobytes()), "all_finite": True,
                         "zero_values": int((value == 0).sum()),
                         "l2_norm": float(np.linalg.norm(value)),
                         "max_abs": float(abs(value).max()), "mean": float(value.mean())}
        if not name.endswith(".A"):
            continue
        stem = name[:-2]
        companion = stem + ".B"
        if companion not in arrays or arrays[companion].shape[1] != value.shape[0]:
            raise ValueError("unpaired low-rank factors")
        product = arrays[companion].astype(np.float64) @ value
        spectrum = np.linalg.svd(product, compute_uv=False)
        tolerance = max(product.shape) * np.finfo(np.float64).eps * spectrum[0]
        row = {"unscaled_shape": list(product.shape), "factor_rank_upper_bound": value.shape[0],
               "unscaled_BA_frobenius": float(np.linalg.norm(product)),
               "singular_values": spectrum.tolist(), "numerical_rank_tolerance": float(tolerance),
               "numerical_rank": int((spectrum > tolerance).sum()),
               "unscaled_BA_f64_sha256": digest(product.astype("<f8").tobytes())}
        if parent is not None:
            if (name in parent) != (companion in parent):
                raise ValueError("unpaired parent factor")
            row["parent_factor_pair_present"] = name in parent
            if name in parent:
                old = parent[companion].astype(np.float64) @ parent[name].astype(np.float64)
                if old.shape != product.shape:
                    raise ValueError("parent operator shape differs")
                difference = product - old
                row.update(parent_factor_rank=parent[name].shape[0],
                           parent_unscaled_BA_frobenius=float(np.linalg.norm(old)),
                           unscaled_operator_delta_frobenius=float(np.linalg.norm(difference)),
                           unscaled_operator_changed_values=int((difference != 0).sum()))
        operators[stem] = row
    return {"schema": "hepta.wsp.r21.adapter-inspection.v1", "source_sha256": expected,
            "source_bytes": len(body), "parent_sha256": parent_sha,
            "stored_parameters": sum(a.size for a in arrays.values()), "tensors": tensors,
            "operators": operators, "model_forward_evaluated": False,
            "adapter_scale_verified": False, "causal_salience_established": False,
            "live_training_modified": False,
            "interpretation": "B@A is invariant to invertible factor-basis changes; tensor magnitudes alone are not causal attribution."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--parent-sha256")
    args = parser.parse_args()
    if (args.parent is None) != (args.parent_sha256 is None):
        parser.error("parent path and SHA must be supplied together")
    print(json.dumps(describe(args.source, args.sha256, args.parent, args.parent_sha256),
                     indent=2, allow_nan=False))
