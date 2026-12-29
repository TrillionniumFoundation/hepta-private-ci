"""New 4096-bit exact records for F64 probability envelopes; not the old bridge codec."""
from fractions import Fraction
from math import gcd
import json
import re
import struct

MAX_BITS = 4096
MAX_NODES = 40000
MAX_DEPTH = 32
DECIMAL = re.compile(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)\Z")

def encode(value):
    remaining = [MAX_NODES]
    def walk(item, depth):
        remaining[0] -= 1
        if remaining[0] < 0 or depth > MAX_DEPTH:
            raise ValueError("Exact record node/depth bound")
        if item is None or type(item) is bool or type(item) is str:
            return item
        if type(item) is int:
            if abs(item).bit_length() > MAX_BITS:
                raise ValueError("Exact record integer exceeds 4096 bits")
            return {"type": "integer", "decimal": str(item)}
        if type(item) is Fraction:
            if max(abs(item.numerator).bit_length(),
                   item.denominator.bit_length()) > MAX_BITS:
                raise ValueError("Exact record rational exceeds 4096 bits")
            return {"type": "fraction", "numerator": str(item.numerator),
                    "denominator": str(item.denominator)}
        if type(item) is float:
            # Preserve an invalid ABI/Fraction input's original F64 word.
            # It is never used as a scientific arithmetic input.
            return {"type": "rejected_float_word",
                    "big_endian_hex": struct.pack(">d", item).hex()}
        if type(item) in (tuple, list):
            return {"type": "tuple" if type(item) is tuple else "list",
                    "items": [walk(x, depth + 1) for x in item]}
        if type(item) is dict and all(type(k) is str for k in item):
            return {"type": "mapping",
                    "items": [[k, walk(item[k], depth + 1)] for k in sorted(item)]}
        raise ValueError("Unsupported exact record type")
    return walk(value, 0)

def decode(value):
    remaining = [MAX_NODES]
    def integer(text):
        if (type(text) is not str or len(text) > 1235
                or DECIMAL.fullmatch(text) is None):
            raise ValueError("Canonical bounded decimal integer")
        number = int(text)
        if abs(number).bit_length() > MAX_BITS:
            raise ValueError("Decoded integer exceeds 4096 bits")
        return number
    def walk(item, depth):
        remaining[0] -= 1
        if remaining[0] < 0 or depth > MAX_DEPTH:
            raise ValueError("Exact record node/depth bound")
        if item is None or type(item) is bool or type(item) is str:
            return item
        if type(item) is not dict or type(item.get("type")) is not str:
            raise ValueError("Tagged exact record required")
        kind = item["type"]
        if kind == "integer" and set(item) == {"type", "decimal"}:
            return integer(item["decimal"])
        if kind == "fraction" and set(item) == {"type", "numerator", "denominator"}:
            n, d = integer(item["numerator"]), integer(item["denominator"])
            if d <= 0 or gcd(abs(n), d) != 1:
                raise ValueError("Positive reduced rational denominator")
            return Fraction(n, d)
        if kind == "rejected_float_word" and set(item) == {"type", "big_endian_hex"}:
            text = item["big_endian_hex"]
            if (type(text) is not str or len(text) != 16
                    or re.fullmatch("[0-9a-f]{16}", text) is None):
                raise ValueError("Exact lowercase F64 word")
            return struct.unpack(">d", bytes.fromhex(text))[0]
        if kind in ("tuple", "list") and set(item) == {"type", "items"}:
            if type(item["items"]) is not list:
                raise ValueError("Ordered record items")
            values = [walk(x, depth + 1) for x in item["items"]]
            return tuple(values) if kind == "tuple" else values
        if kind == "mapping" and set(item) == {"type", "items"}:
            rows = item["items"]
            if type(rows) is not list:
                raise ValueError("Ordered mapping rows")
            result, previous = {}, None
            for row in rows:
                if (type(row) is not list or len(row) != 2 or type(row[0]) is not str
                        or previous is not None and row[0] <= previous):
                    raise ValueError("Unique strictly sorted mapping keys")
                previous = row[0]
                result[row[0]] = walk(row[1], depth + 1)
            return result
        raise ValueError("Unknown tag or additional fields")
    return walk(value, 0)

def canonical_bytes(value):
    return (json.dumps(encode(value), sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")

def clone(value):
    """Detach callback data without lossy integer/float conversion."""
    return decode(encode(value))
