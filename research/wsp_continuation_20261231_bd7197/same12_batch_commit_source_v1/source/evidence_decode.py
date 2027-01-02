"""Byte-only decoder for source-bound exact evidence; never imports task math."""
import hashlib
import json

SCHEMA = "hepta.exact-evidence.string-token.v1"
MAX_BYTES = 3 * 1024 * 1024
MAX_SEGMENTS = 49153
MIN_TOKEN_BYTES = 128
MAX_TOKENS = 32768

def need(ok, code):
    if not ok:
        raise ValueError(code)

def parse(raw):
    need(type(raw) is bytes and len(raw) <= MAX_BYTES, "CODEC_RECORD_SIZE")
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "CODEC_UNIQUE_JSON_KEYS")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("CODEC_NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),
                       ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def decode_object(record, expected_id):
    obj = parse(record)
    need(type(obj) is dict and set(obj) == {"id","raw_ascii","sha256","bytes"},
         "CODEC_OBJECT_FIELDS")
    need(type(expected_id) is int and 0 <= expected_id < MAX_TOKENS
         and type(obj["id"]) is int and obj["id"] == expected_id,
         "CODEC_OBJECT_ID")
    need(type(obj["raw_ascii"]) is str and type(obj["bytes"]) is int
         and type(obj["sha256"]) is str, "CODEC_OBJECT_TYPES")
    token = obj["raw_ascii"].encode("ascii")
    need(MIN_TOKEN_BYTES <= len(token) <= MAX_BYTES
         and len(token) == obj["bytes"]
         and hashlib.sha256(token).hexdigest() == obj["sha256"],
         "CODEC_OBJECT_BYTES")
    decoded = parse(token)
    need(type(decoded) is str and canonical(decoded)[:-1] == token,
         "CODEC_COMPLETE_CANONICAL_STRING_TOKEN")
    need(canonical(obj) == record, "CODEC_CANONICAL_OBJECT_RECORD")
    return token

def restore(raw, get_object):
    """get_object(id) must return exact complete token bytes.
    Visibility/readback and durable-commit qualification belong to the caller.
    This decoder performs no fsync and makes no durability claim itself.
    """
    value = parse(raw)
    if type(value) is not dict or value.get("schema") != SCHEMA:
        return raw
    need(set(value) == {"schema","logical_bytes","logical_sha256","segments"},
         "CODEC_ENVELOPE_FIELDS")
    need(type(value["logical_bytes"]) is int and 0 <= value["logical_bytes"] <= MAX_BYTES
         and type(value["logical_sha256"]) is str
         and type(value["segments"]) is list and len(value["segments"]) <= MAX_SEGMENTS,
         "CODEC_ENVELOPE_TYPES")
    parts, size = [], 0
    for segment in value["segments"]:
        if type(segment) is int:
            need(0 <= segment < MAX_TOKENS, "CODEC_REFERENCE_RANGE")
            piece = get_object(segment)
            need(type(piece) is bytes and MIN_TOKEN_BYTES <= len(piece) <= MAX_BYTES,
                 "CODEC_OBJECT_CALLBACK_BYTES")
        else:
            need(type(segment) is str, "CODEC_LITERAL_TYPE")
            piece = segment.encode("ascii")
        size += len(piece)
        need(size <= value["logical_bytes"], "CODEC_EXPANSION_BOUND")
        parts.append(piece)
    result = b"".join(parts)
    need(size == value["logical_bytes"]
         and hashlib.sha256(result).hexdigest() == value["logical_sha256"],
         "CODEC_LOGICAL_IDENTITY")
    need(canonical(parse(result)) == result, "CODEC_ORIGINAL_CANONICAL_JSON")
    return result
