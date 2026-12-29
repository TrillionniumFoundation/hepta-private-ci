"""Strict saved-byte binding only; no files, imports of candidates, or models."""
import hashlib
import json
import math
import struct

MAX_JSON_NODES = 500000
MAX_JSON_DEPTH = 64
MAX_STRING_CHARS = 65536


def _pairs(rows):
    result = {}
    for key, value in rows:
        if key in result:
            raise ValueError("duplicate saved JSON key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("nonfinite saved JSON constant: " + value)


def parse_saved(raw, work, receipt, label, max_bytes):
    if type(raw) is not bytes or not 0 < len(raw) <= max_bytes:
        raise ValueError("bounded original saved UTF-8 bytes required")
    work.hit("radial_saved_bytes", len(raw))
    pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    receipt.setdefault("input_files", {})[label] = pin
    progress = {"nodes": 0, "max_depth": 0, "parsed": False, "complete": False}
    receipt.setdefault("input_structures", {})[label] = progress
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                       parse_constant=_constant)
    progress["parsed"] = True
    pending, nodes = [(value, 0)], 0
    while pending:
        item, depth = pending.pop()
        nodes += 1
        progress["nodes"] = nodes
        progress["max_depth"] = max(progress["max_depth"], depth)
        work.hit("radial_saved_json_node", nodes, depth)
        if nodes > MAX_JSON_NODES or depth > MAX_JSON_DEPTH:
            raise ValueError("saved JSON structural bound")
        kind = type(item)
        if kind is dict:
            if any(type(key) is not str or len(key) > MAX_STRING_CHARS for key in item):
                raise ValueError("saved JSON bounded string keys")
            pending.extend((child, depth + 1) for child in item.values())
        elif kind is list:
            pending.extend((child, depth + 1) for child in item)
        elif kind is str:
            if len(item) > MAX_STRING_CHARS:
                raise ValueError("saved JSON string bound")
        elif kind is float:
            if not math.isfinite(item):
                raise ValueError("saved JSON finite binary64 scalar")
        elif kind is int:
            work.hit("radial_saved_json_integer", item)
        elif kind not in (bool, type(None)):
            raise ValueError("unsupported saved JSON value")
    progress["complete"] = True
    return value, pin


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def require_pin(expected, actual):
    if (type(expected) is not dict or type(expected.get("bytes")) is not int
            or expected["bytes"] != actual["bytes"]
            or expected.get("sha256") != actual["sha256"]):
        raise ValueError("saved bytes differ from the original recorded pin")


def words(values, work, size=4):
    if size not in (3, 4) or type(values) is not list or len(values) != size:
        raise ValueError("fixed three/four saved binary64 values required")
    result = []
    for value in values:
        work.hit("radial_saved_word_binding")
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("original saved float word required")
        result.append(struct.pack(">d", value).hex())
    return result
