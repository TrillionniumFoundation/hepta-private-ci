"""Exact bounded JSON representation; no decimal Fraction conversion."""

from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import json

from .q_contract import WIRE_DEPTH_CAP, WIRE_FRACTION_BITS, WIRE_NODE_CAP


def wire(value):
    count = 0

    def encode(current, depth):
        nonlocal count
        count += 1
        if count > WIRE_NODE_CAP or depth > WIRE_DEPTH_CAP:
            raise ValueError("QUALIFICATION_WIRE_SHAPE_CAP")
        if current is None or type(current) is bool:
            return current
        if type(current) is int:
            if current.bit_length() > 256:
                raise ValueError("QUALIFICATION_METADATA_INT_BITS")
            return current
        if type(current) is str:
            if len(current.encode("utf-8")) > 131072:
                raise ValueError("QUALIFICATION_WIRE_STRING_CAP")
            return current
        if type(current) is Fraction:
            n, d = current.numerator, current.denominator
            if (d <= 0 or n.bit_length() > WIRE_FRACTION_BITS
                    or d.bit_length() > WIRE_FRACTION_BITS):
                raise ValueError("FIXED_FIXTURE_FRACTION_BITS")
            return {"$fraction": [format(n, "x"), format(d, "x")]}
        if type(current) is tuple:
            return {"$tuple": [encode(x, depth + 1) for x in current]}
        if type(current) is list:
            return [encode(x, depth + 1) for x in current]
        if type(current) is dict:
            if any(type(k) is not str for k in current):
                raise TypeError("QUALIFICATION_WIRE_KEY")
            return {k: encode(v, depth + 1) for k, v in current.items()}
        if is_dataclass(current) and not isinstance(current, type):
            kind = type(current)
            if kind.__module__ not in {
                    "joint_mass_trainable_critic_v1.contract",
                    "joint_mass_trainable_critic_v1.work"}:
                raise TypeError("QUALIFICATION_DATACLASS_MODULE")
            return {"$type": kind.__module__ + "." + kind.__qualname__,
                    "fields": {f.name: encode(getattr(current, f.name), depth + 1)
                               for f in fields(current)}}
        raise TypeError("QUALIFICATION_WIRE_TYPE:" + type(current).__name__)

    return encode(value, 0)


def raw_json(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")


def fingerprint(value):
    raw = raw_json(wire(value))
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(condition, code):
    if not condition:
        raise AssertionError(code)
