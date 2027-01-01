"""Lossless bounded typed data, including deliberately invalid fixtures."""
from fractions import Fraction
from types import SimpleNamespace
import struct

FIELDS = {
    "BridgeCase": ("name", "words", "expected_exception", "expected_code", "checkpoint_mode", "work_seed"),
    "PointCase": ("name", "problem", "weights", "expected_exception"),
    "BatchCase": ("name", "rows", "expected_exception", "expected_code", "checkpoint_mode", "operation_limit"),
    "QuantizedRow": ("source_words", "exact_source_sum", "source_common_units_sum",
                     "counts", "probabilities", "remainder_increments", "work_items"),
    "Problem": ("task_id", "law_id", "fee_catalog_id", "utility_id", "model_ids",
                "modalities", "eta", "nodes", "supports", "information_scope"),
    "Modality": ("modality_id", "label_ids", "context_ids", "predictions"),
    "JointLogLeaf": ("scenario_id", "contexts", "outcomes"),
    "ChanceNode": ("children", "probabilities"), "PaidSupport": ("mask", "fees")}


def encode(value, registry=None):
    registry = {} if registry is None else registry
    visits = [0]
    def visit(x, depth):
        visits[0] += 1
        if visits[0] > 200000 or depth > 64:
            raise ValueError("CAPTURE_STRUCTURE_CAP")
        t = type(x)
        if x is None or t is bool:
            return {"t": "none" if x is None else "bool", "v": x}
        if t is int:
            if x.bit_length() > 4096:
                raise ValueError("CAPTURE_INTEGER_CAP")
            return {"t": "int", "v": str(x)}
        if t is str:
            if len(x) > 131072:
                raise ValueError("CAPTURE_STRING_CAP")
            return {"t": "str", "v": x}
        if t is float:
            return {"t": "f64", "v": struct.pack(">d", x).hex()}
        if t is Fraction:
            return {"t": "fraction", "v": [str(x.numerator), str(x.denominator)]}
        if t in (tuple, list):
            return {"t": "tuple" if t is tuple else "list",
                    "v": [visit(y, depth + 1) for y in x]}
        if t is dict:
            if any(type(k) is not str for k in x):
                raise TypeError("CAPTURE_STRING_KEYS")
            return {"t": "dict", "v": [[k, visit(x[k], depth + 1)] for k in sorted(x)]}
        if t in registry:
            name = registry[t]
            return {"t": name, "v": [[k, visit(getattr(x, k), depth + 1)]
                    for k in FIELDS[name]]}
        raise TypeError("CAPTURE_UNSUPPORTED_TYPE")
    return visit(value, 0)


def decode(value):
    visits = [0]
    def integer(s):
        if type(s) is not str or len(s) > 1235:
            raise ValueError("CAPTURE_INTEGER")
        n = int(s)
        if str(n) != s or n.bit_length() > 4096:
            raise ValueError("CAPTURE_INTEGER")
        return n
    def visit(x, depth):
        visits[0] += 1
        if visits[0] > 200000 or depth > 64 or type(x) is not dict or set(x) != {"t", "v"}:
            raise ValueError("CAPTURE_SCHEMA")
        tag, v = x["t"], x["v"]
        if tag == "none" and v is None:
            return None
        if tag == "bool" and type(v) is bool:
            return v
        if tag == "int":
            return integer(v)
        if tag == "str" and type(v) is str and len(v) <= 131072:
            return v
        if tag == "f64" and type(v) is str and len(v) == 16:
            raw = bytes.fromhex(v)
            if raw.hex() != v:
                raise ValueError("CAPTURE_F64")
            return struct.unpack(">d", raw)[0]
        if tag == "fraction" and type(v) is list and len(v) == 2:
            n, d = map(integer, v)
            if d <= 0:
                raise ValueError("CAPTURE_FRACTION")
            out = Fraction(n, d)
            if (out.numerator, out.denominator) != (n, d):
                raise ValueError("CAPTURE_NONCANONICAL_FRACTION")
            return out
        if tag in ("tuple", "list") and type(v) is list:
            out = [visit(y, depth + 1) for y in v]
            return tuple(out) if tag == "tuple" else out
        if tag == "dict" or tag in FIELDS:
            if type(v) is not list or any(type(z) is not list or len(z) != 2 for z in v):
                raise ValueError("CAPTURE_FIELDS")
            keys = [z[0] for z in v]
            if any(type(k) is not str for k in keys) or len(set(keys)) != len(keys):
                raise ValueError("CAPTURE_KEYS")
            if tag in FIELDS and tuple(keys) != FIELDS[tag]:
                raise ValueError("CAPTURE_FIELD_ORDER")
            if tag == "dict" and keys != sorted(keys):
                raise ValueError("CAPTURE_DICT_ORDER")
            out = {k: visit(y, depth + 1) for k, y in v}
            return out if tag == "dict" else SimpleNamespace(**out)
        raise ValueError("CAPTURE_TAG")
    return visit(value, 0)
