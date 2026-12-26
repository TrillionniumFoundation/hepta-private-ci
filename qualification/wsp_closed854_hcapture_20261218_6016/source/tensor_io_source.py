"""Restricted complete Fit53 F32 storage, loaded into original FP64 Actor.

This is not an F32 arithmetic implementation. Every accepted file contains all
four tensors and no aliases, gaps, trailing bytes, or nonfinite F32 words.
"""
import copy
import ctypes
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import numpy as np
import scipy
import scipy.optimize
from original import numeric_profile

TENSORS = (("w1", (48, 85)), ("b1", (48,)), ("w2", (4, 48)), ("b2", (4,)))

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_json(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

def write_json(path, value):
    path = Path(path)
    raw = canonical(value) + b"\n"
    if path.suffix == ".gz":
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as handle:
        handle.write(raw)

def physical_template(model):
    if set(model["network"]) != {k for k, _ in TENSORS}:
        raise ValueError("all four network tensors required")
    return {k: v for k, v in model.items() if k != "network"}

def encode_f32(model):
    header, chunks, offset, mapping = {}, [], 0, []
    for key, shape in TENSORS:
        original = np.asarray(model["network"][key], dtype=np.float64)
        if original.shape != shape or not np.isfinite(original).all():
            raise ValueError("invalid original tensor")
        array = original.astype("<f4", order="C")
        if not np.isfinite(array).all():
            raise ValueError("F32 conversion overflow")
        raw = array.tobytes(order="C")
        name = "network." + key
        header[name] = {"dtype": "F32", "shape": list(shape),
                        "data_offsets": [offset, offset + len(raw)]}
        mapping.append({"name": name, "model_path": ["network", key],
            "shape": list(shape), "dtype": "F32", "words": array.size,
            "data_offsets": [offset, offset + len(raw)], "order": "C"})
        chunks.append(raw)
        offset += len(raw)
    encoded_header = canonical(header)
    encoded_header += b" " * (-len(encoded_header) % 8)
    raw = struct.pack("<Q", len(encoded_header)) + encoded_header + b"".join(chunks)
    for row in mapping:
        row["absolute_byte_offsets"] = [8 + len(encoded_header) + x for x in row["data_offsets"]]
    return raw, mapping

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate tensor/header field")
        result[key] = value
    return result

def decode_f32(raw):
    if len(raw) < 8:
        raise ValueError("short safetensors file")
    length = struct.unpack("<Q", raw[:8])[0]
    if not 0 < length <= 4096 or 8 + length > len(raw):
        raise ValueError("header extent")
    header = json.loads(raw[8:8+length], object_pairs_hook=no_duplicates)
    if set(header) != {"network." + key for key, _ in TENSORS}:
        raise ValueError("complete exact four tensor names required")
    offset, network = 0, {}
    for key, shape in TENSORS:
        row = header["network." + key]
        count = int(np.prod(shape))
        if (set(row) != {"dtype", "shape", "data_offsets"} or row["dtype"] != "F32"
                or row["shape"] != list(shape)
                or row["data_offsets"] != [offset, offset + 4 * count]):
            raise ValueError("tensor shape/type/canonical contiguous extent")
        array = np.frombuffer(raw, dtype="<f4", count=count, offset=8+length+offset).reshape(shape)
        if not np.isfinite(array).all():
            raise ValueError("nonfinite F32 word")
        network[key] = array.astype(np.float64).tolist()
        offset += 4 * count
    if 8 + length + offset != len(raw):
        raise ValueError("trailing bytes or incomplete tensor data")
    return network

def from_safetensors(template, path, expected_sha256=None):
    raw = Path(path).read_bytes()
    if expected_sha256 is not None and sha(raw) != expected_sha256:
        raise ValueError("full safetensors SHA mismatch")
    model = copy.deepcopy(template)
    model["network"] = decode_f32(raw)
    if canonical(physical_template(model)) != canonical(physical_template(template)):
        raise ValueError("non-network physical template changed")
    return model

def active_profile():
    profile = numeric_profile(np)
    if sys.platform != "linux" or sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
        raise ValueError("Linux IEEE binary64 required")
    fegetround = ctypes.CDLL(None).fegetround
    fegetround.argtypes, fegetround.restype = [], ctypes.c_int
    mode = int(fegetround())
    if mode != 0:
        raise ValueError("round-to-nearest-even required")
    profile.update({"scipy": scipy.__version__, "float_radix": sys.float_info.radix,
        "float_mant_dig": sys.float_info.mant_dig, "float_max_exp": sys.float_info.max_exp,
        "active_fegetround": mode, "fe_tonearest_linux_abi": 0})
    return profile
