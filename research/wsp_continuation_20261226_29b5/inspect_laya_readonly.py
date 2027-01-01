"""Bounded, read-only safetensors diagnostics; never runs or edits a model.

Reports base-relative cumulative adapter geometry, not the trainer's parent-
relative plasticity budget, prediction quality, calibration or trading value.
"""
import argparse
import hashlib
import json
from math import prod
from pathlib import Path
import struct
import numpy as np

DTYPES = {"F16": ("<f2", 2), "F32": ("<f4", 4), "F64": ("<f8", 8)}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def unique_object(pairs):
    output = {}
    for key, value in pairs:
        require(key not in output, "DUPLICATE_HEADER_KEY")
        output[key] = value
    return output


def header(path):
    size = path.stat().st_size
    with path.open("rb") as stream:
        raw = stream.read(8)
        require(len(raw) == 8, "SHORT_HEADER_LENGTH")
        length = struct.unpack("<Q", raw)[0]
        require(2 <= length <= min(16 * 1024 * 1024, size - 8), "HEADER_LENGTH")
        parsed = json.loads(stream.read(length), object_pairs_hook=unique_object)
    entries = {}
    for name, entry in parsed.items():
        if name == "__metadata__":
            continue
        require(entry["dtype"] in DTYPES, "UNSUPPORTED_DTYPE")
        shape = entry["shape"]
        require(isinstance(shape, list) and all(type(x) is int and x >= 0 for x in shape), "SHAPE")
        offsets = entry["data_offsets"]
        require(len(offsets) == 2 and all(type(x) is int for x in offsets), "OFFSETS")
        start, end = offsets
        require(0 <= start <= end <= size - 8 - length, "BOUNDS")
        require(end - start == prod(shape) * DTYPES[entry["dtype"]][1], "ELEMENT_BYTES")
        entries[name] = entry
    cursor = 0
    for start, end in sorted(e["data_offsets"] for e in entries.values()):
        require(start == cursor, "GAP_OR_OVERLAP")
        cursor = end
    require(cursor == size - 8 - length, "TRAILING_BYTES")
    return size, 8 + length, entries


def tensor(path, start, entry):
    begin, end = entry["data_offsets"]
    require(end - begin <= 4 * 1024 * 1024, "READ_BUDGET_EXCEEDED")
    with path.open("rb") as stream:
        stream.seek(start + begin)
        raw = stream.read(end - begin)
    require(len(raw) == end - begin, "SHORT_TENSOR")
    value = np.frombuffer(raw, dtype=DTYPES[entry["dtype"]][0]).reshape(entry["shape"])
    require(np.isfinite(value).all(), "NONFINITE_SELECTED_TENSOR")
    return value.astype(np.float64)


def identity(path, verify):
    if not verify:
        return None
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect(base, adapter, hash_base=False):
    before = [(p.stat().st_size, p.stat().st_mtime_ns, p.stat().st_ino) for p in (base, adapter)]
    size, start, entries = header(base)
    small_size, small_start, factors = header(adapter)
    require(small_size <= 1024 * 1024, "ADAPTER_READ_BUDGET")
    adapter_values = {name: tensor(adapter, small_start, entry) for name, entry in factors.items()}
    expected = {"model." + name + "." + factor for name in ("act_head.2", "scorer.1", "scorer.3") for factor in ("A", "B")}
    require(set(adapter_values) == expected, "PROFILE_FACTOR_SET")
    rows = []
    for name, shape in (("act_head.2", (2, 64)), ("scorer.1", (4, 768)), ("scorer.3", (1, 768))):
        weight = tensor(base, start, entries[name + ".weight"])
        chosen = weight[:shape[0], :shape[1]]
        a, b = (adapter_values["model." + name + "." + x] for x in ("A", "B"))
        require(b.shape[1] == a.shape[0] and (b.shape[0], a.shape[1]) == shape, "FACTOR_SHAPE")
        delta = b @ a
        require(np.isfinite(delta).all(), "NONFINITE_DELTA")
        merged = (chosen.astype(np.float32) + delta.astype(np.float32)).astype(np.float64)
        rows.append({"module": name, "shape": list(weight.shape), "editable_coordinates": prod(shape),
                     "factor_rank": a.shape[0], "base_full_layer_norm": float(np.linalg.norm(weight)),
                     "base_selected_norm": float(np.linalg.norm(chosen)),
                     "BA_binary64_norm": float(np.linalg.norm(delta)),
                     "BA_singular_values": np.linalg.svd(delta, compute_uv=False).tolist(),
                     "cumulative_base_relative_norm": float(np.linalg.norm(delta) / np.linalg.norm(weight)),
                     "stored_f32_merge_roundoff_norm": float(np.linalg.norm(merged - chosen - delta))})
    output = {"schema": "hepta.wsp.readonly-safetensors-diagnostic.v1",
              "base": {"bytes": size, "sha256": identity(base, hash_base), "full_sha256_computed": hash_base,
                       "tensor_count": len(entries), "scalar_count": sum(prod(e["shape"]) for e in entries.values()),
                       "full_tensor_numeric_scan": False},
              "adapter": {"bytes": small_size, "sha256": identity(adapter, True),
                          "tensor_count": len(factors), "scalar_count": sum(x.size for x in adapter_values.values()),
                          "all_finite": True},
              "layers": rows, "new_forwards": 0, "gradient_steps": 0, "parameter_writes": 0,
              "parent_relative_budget_evaluated": False, "prediction_quality_evaluated": False,
              "merge_caveat": "A single merged F32 matrix does not establish equivalence to the deployed two-stage F32 adapter forward."}
    after = [(p.stat().st_size, p.stat().st_mtime_ns, p.stat().st_ino) for p in (base, adapter)]
    require(before == after, "FILE_CHANGED_DURING_READ")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--hash-base", action="store_true")
    args = parser.parse_args()
    print(json.dumps(inspect(args.base, args.adapter, args.hash_base), sort_keys=True))


if __name__ == "__main__":
    main()
