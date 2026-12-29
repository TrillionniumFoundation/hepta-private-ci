"""Inert portable-frame decoder. Standard library only; no producer imports.

Words are stored as bytes, never evaluated as an expression. Fraction strings,
container tags and earlier-receipt references remain distinct in memory.
"""
import base64
import hashlib
import json
import struct


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def strict_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "Duplicate JSON key")
            out[key] = value
        return out
    def constant(value):
        raise ValueError("Non-JSON number: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


class F64Word:
    __slots__ = ("raw",)
    def __init__(self, raw):
        require(type(raw) is bytes and len(raw) == 8, "F64 word size")
        self.raw = raw


class F64Vector:
    __slots__ = ("raw", "length")
    def __init__(self, raw):
        require(type(raw) is bytes and len(raw) % 8 == 0, "F64 vector size")
        self.raw = raw
        self.length = len(raw) // 8


class FractionWord:
    __slots__ = ("numerator", "denominator")
    def __init__(self, numerator, denominator):
        for value in (numerator, denominator):
            require(type(value) is str and 1 <= len(value) <= 4096,
                    "Fraction integer text size/type")
            require(str(int(value)) == value, "Noncanonical Fraction integer text")
        require(int(denominator) > 0, "Fraction denominator must be positive")
        self.numerator, self.denominator = numerator, denominator


class ReceiptWord:
    __slots__ = ("record_id", "bytes", "sha256")
    def __init__(self, record_id, item):
        self.record_id = record_id
        self.bytes = item[1]
        self.sha256 = item[2]
    def original(self):
        return {"record_id": self.record_id, "bytes": self.bytes,
                "sha256": self.sha256, "durable": True}


def decode(encoded, raw, record_id, index):
    ranges = []
    stats = {"scalar_f64": 0, "vector_f64": 0, "vector_words": 0,
             "fraction": 0, "bytes": 0, "tuple": 0, "list": 0,
             "dict": 0, "receipt": 0, "visits": 0, "max_depth": 0,
             "nonfinite_words": 0, "negative_zero_words": 0}
    receipt_ids = []
    def words(lo, length):
        require(type(lo) is int and type(length) is int and lo >= 0 and length >= 0,
                "Raw range exact nonnegative integers")
        hi = lo + length
        require(hi <= len(raw), "Raw range outside saved payload")
        ranges.append((lo, hi))
        return raw[lo:hi]
    def visit(value, depth):
        stats["visits"] += 1
        stats["max_depth"] = max(stats["max_depth"], depth)
        require(stats["visits"] <= 250000 and depth <= 96, "Inert graph bound")
        if value is None or type(value) in (str, int, bool):
            return value
        if type(value) is list:
            stats["list"] += 1
            return [visit(v, depth + 1) for v in value]
        require(type(value) is dict and len(value) == 1, "Registered typed tag required")
        tag, body = next(iter(value.items()))
        if tag == "$f64":
            stats["scalar_f64"] += 1
            return F64Word(words(body, 8))
        if tag == "$vector_f64":
            require(type(body) is list and len(body) == 2, "Vector descriptor layout")
            lo, n = body
            require(type(n) is int and n >= 0, "Vector length exact integer")
            stats["vector_f64"] += 1
            stats["vector_words"] += n
            return F64Vector(words(lo, n * 8))
        if tag == "$fraction":
            require(type(body) is list and len(body) == 2, "Fraction descriptor layout")
            stats["fraction"] += 1
            return FractionWord(*body)
        if tag == "$bytes":
            require(type(body) is str, "Base64 bytes text")
            decoded = base64.b64decode(body, validate=True)
            require(base64.b64encode(decoded).decode() == body, "Canonical base64 bytes")
            stats["bytes"] += 1
            return decoded
        if tag == "$tuple":
            require(type(body) is list, "Tuple descriptor layout")
            stats["tuple"] += 1
            return tuple(visit(v, depth + 1) for v in body)
        if tag == "$dict":
            require(type(body) is list, "Dictionary descriptor layout")
            stats["dict"] += 1
            result = {}
            for pair in body:
                require(type(pair) is list and len(pair) == 2 and type(pair[0]) is str,
                        "Dictionary pair layout")
                require(pair[0] not in result, "Duplicate typed dictionary key")
                result[pair[0]] = visit(pair[1], depth + 1)
            return result
        if tag == "$receipt":
            require(type(body) is int and 0 <= body < record_id, "Earlier receipt only")
            stats["receipt"] += 1
            receipt_ids.append(body)
            return ReceiptWord(body, index[body])
        raise ValueError("Unknown inert tag: " + str(tag))
    result = visit(encoded, 0)
    cursor = 0
    for lo, hi in sorted(ranges):
        require(lo == cursor and hi >= lo, "Raw word coverage: gap, overlap or reversed range")
        cursor = hi
    require(cursor == len(raw) and len(raw) % 8 == 0, "Complete raw F64 payload coverage")
    for (bits,) in struct.iter_unpack("<Q", raw):
        stats["nonfinite_words"] += ((bits >> 52) & 2047) == 2047
        stats["negative_zero_words"] += bits == 9223372036854775808
    require(stats["scalar_f64"] + stats["vector_words"] == len(raw) // 8,
            "Every raw F64 word decoded exactly once")
    return result, stats, receipt_ids


def project(value):
    """The producer's public JSON representation, obtained only by decoding."""
    if type(value) is F64Word:
        return struct.unpack("<d", value.raw)[0]
    if type(value) is F64Vector:
        return {"original_type": "binary64_vector",
                "values": [v for (v,) in struct.iter_unpack("<d", value.raw)]}
    if type(value) is FractionWord:
        return {"original_type": "Fraction", "numerator": value.numerator,
                "denominator": value.denominator}
    if type(value) is ReceiptWord:
        return value.original()
    if type(value) is bytes:
        return {"original_type": "bytes", "hex": value.hex()}
    if type(value) in (list, tuple):
        return [project(v) for v in value]
    if type(value) is dict:
        return {k: project(v) for k, v in value.items()}
    require(value is None or type(value) in (str, int, bool), "Public projection type")
    return value


def exact_view(value):
    if type(value) is F64Word:
        return {"type": "binary64", "f64le_hex": value.raw.hex()}
    if type(value) is F64Vector:
        return {"type": "binary64_vector", "length": value.length,
                "f64le_base64": base64.b64encode(value.raw).decode(), "sha256": sha(value.raw)}
    if type(value) is FractionWord:
        return {"type": "Fraction", "numerator": value.numerator, "denominator": value.denominator}
    if type(value) is ReceiptWord:
        return {"type": "earlier_receipt", "value": value.original()}
    if type(value) is bytes:
        return {"type": "bytes", "base64": base64.b64encode(value).decode()}
    if type(value) is tuple:
        return {"type": "tuple", "items": [exact_view(v) for v in value]}
    if type(value) is list:
        return [exact_view(v) for v in value]
    if type(value) is dict:
        return {"type": "dict", "ordered_items": [[k, exact_view(v)] for k, v in value.items()]}
    return value


def same_json_words(left, right):
    """JSON equality with bool/int and signed-zero distinctions retained."""
    if type(left) is not type(right):
        return False
    if type(left) is float:
        return struct.pack("<d", left) == struct.pack("<d", right)
    if type(left) is dict:
        return left.keys() == right.keys() and all(same_json_words(left[k], right[k]) for k in left)
    if type(left) is list:
        return len(left) == len(right) and all(same_json_words(x, y) for x, y in zip(left, right))
    return left == right
