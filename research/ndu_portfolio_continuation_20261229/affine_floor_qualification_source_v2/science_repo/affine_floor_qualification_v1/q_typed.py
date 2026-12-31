"""Serialize actual fixed-domain objects, including tuple/list distinctions."""
import sys
from dataclasses import fields, is_dataclass
from enum import Enum
from fractions import Fraction
from .q_schema import ENUM_CLASS, SCHEMAS

def pack(value, clock):
    count = [0]

    def visit(item, depth):
        clock.io_check()
        count[0] += 1
        if count[0] > 8192 or depth > 24:
            raise ValueError("typed original structural cap")
        kind = type(item)
        if item is None:
            return {"t": "none"}
        if kind is bool:
            return {"t": "bool", "v": item}
        if kind is int:
            if item.bit_length() > 256:
                raise ValueError("typed original integer cap")
            return {"t": "int", "v": str(item)}
        if kind is str:
            if len(item) > 65536:
                raise ValueError("typed original text cap")
            return {"t": "str", "v": item}
        if kind is bytes:
            if len(item) > 32768:
                raise ValueError("typed original bytes cap")
            return {"t": "bytes", "hex": item.hex()}
        if kind is Fraction:
            if item.numerator.bit_length() > 256 or item.denominator.bit_length() > 256:
                raise ValueError("typed original fraction cap")
            return {"t": "fraction", "n": str(item.numerator), "d": str(item.denominator)}
        if kind in (tuple, list):
            if len(item) > 256:
                raise ValueError("typed original sequence cap")
            return {"t": "tuple" if kind is tuple else "list",
                    "v": [visit(x, depth + 1) for x in item]}
        if kind is dict:
            if len(item) > 32 or any(type(k) is not str for k in item):
                raise ValueError("typed original mapping cap")
            return {"t": "dict", "v": [[k, visit(item[k], depth + 1)] for k in sorted(item)]}
        name = kind.__module__ + "." + kind.__qualname__
        module = sys.modules.get(kind.__module__)
        if module is None or getattr(module, kind.__name__, None) is not kind:
            raise TypeError("unbound original type")
        if isinstance(item, Enum) and name == ENUM_CLASS:
            return {"t": "enum", "c": name, "v": item.value}
        if (name not in SCHEMAS or not is_dataclass(item)
                or tuple(f.name for f in fields(item)) != SCHEMAS[name]):
            raise TypeError("unsupported original type " + name)
        return {"t": "dataclass", "c": name,
                "f": [[field, visit(getattr(item, field), depth + 1)] for field in SCHEMAS[name]]}

    return visit(value, 0)
