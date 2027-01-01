"""Strict bridge for the original fixed-panel JSON records; no algorithm imports."""
import json
import math
import struct
from trace_binary_codec import CodecError, Frame, META_CAP, checked_frame, require

SHAPES = ((1, 1, 1, 1), (2, 1, 1, 3), (2, 2, 2, 2))
PATTERNS = (("constant", 0), ("constant", 1), ("alternating", 0), ("alternating", 1))
HEADER_KEYS = {"algorithm", "cursor", "flow", "model_id", "state_entries", "mass_sum_hex", "step"}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def bad_constant(value):
    raise CodecError("nonfinite JSON constant: " + value)


def strict_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)
    except (UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise CodecError("invalid strict JSON") from error


def validate_header(header, count, sparse, ordinal=None):
    require(type(header) is dict and set(header) == HEADER_KEYS, "exact original header")
    algorithm = header["algorithm"]
    require(algorithm in ("gaussian", "direct_complement"), "algorithm identity")
    t = header["cursor"]
    require(type(t) is int and 0 <= t <= 64, "cursor")
    require(type(count) is int and type(header["state_entries"]) is int and header["state_entries"] == count,
            "declared original slot count")
    expected = 2178 if algorithm == "gaussian" else (2 if t == 0 else 2 * t * (t + 1))
    require(count == expected and sparse == (algorithm == "direct_complement"), "encoding and shape")
    flow = header["flow"]
    require(type(flow) is dict and set(flow) == {"first", "index", "pattern", "shapes"}, "flow fields")
    index = flow["index"]
    require(type(index) is int and 0 <= index < 12, "flow index")
    require(type(flow["first"]) is int and (flow["pattern"], flow["first"]) == PATTERNS[index % 4],
            "fixed structural pattern")
    require(type(flow["shapes"]) is list and all(type(v) is int for v in flow["shapes"])
            and tuple(flow["shapes"]) == SHAPES[index // 4], "fixed prior")
    model = header["model_id"]
    require(type(model) is str and len(model) == 64 and all(c in "0123456789abcdef" for c in model),
            "original model digest spelling")
    require(type(header["mass_sum_hex"]) is str and type(header["step"]) is dict, "header metadata")
    if ordinal is not None:
        rank = int(sparse) if t == 0 else int(sparse) ^ ((index + t) & 1)
        require(type(ordinal) is int and ordinal == 2 * (65 * index + t) + rank,
                "original alternating stream order")
    return t


def frame_from_original_json(raw, ordinal=None):
    require(type(raw) is bytes and len(raw) <= 2048 + 26 * 8320, "original record byte bound")
    value = strict_json(raw)
    require(type(value) is dict and set(value) == HEADER_KEYS | {"masses_hex"}, "original record fields")
    values = value["masses_hex"]
    require(type(values) is list and 1 <= len(values) <= 8320, "original slot array")
    words = []
    for value_hex in values:
        require(type(value_hex) is str and len(value_hex) <= 26, "original finite hex")
        try:
            value_float = float.fromhex(value_hex)
        except ValueError as error:
            raise CodecError("invalid finite hex") from error
        require(math.isfinite(value_float) and 0 <= value_float <= 1, "original scientific finite domain")
        require(value_float.hex() == value_hex, "noncanonical original hex")
        words.append(struct.unpack("<Q", struct.pack("<d", value_float))[0])
    header = {key: value[key] for key in HEADER_KEYS}
    metadata = canonical(header)
    require(len(metadata) <= META_CAP, "unchanged original header cap")
    sparse = header["algorithm"] == "direct_complement"
    t = validate_header(header, len(words), sparse, ordinal)
    if sparse:
        bound = 2 if t == 0 else t * (t - 1) + 2
        require(sum(word != 0 for word in words) <= bound, "fixed-pattern stored-word support bound")
    require(canonical(value) == raw, "exact original canonical JSON bytes")
    return Frame(tuple(words), metadata, sparse)


def original_json_from_frame(frame, ordinal=None):
    checked_frame(frame)
    header = strict_json(frame.metadata)
    require(canonical(header) == frame.metadata, "canonical original header bytes")
    t = validate_header(header, len(frame.words), frame.sparse, ordinal)
    if frame.sparse:
        bound = 2 if t == 0 else t * (t - 1) + 2
        require(sum(word != 0 for word in frame.words) <= bound, "fixed-pattern support bound")
    values = []
    for word in frame.words:
        value = struct.unpack("<d", struct.pack("<Q", word))[0]
        require(math.isfinite(value) and 0 <= value <= 1, "original scientific finite domain")
        values.append(value.hex())
    raw = canonical(dict(header, masses_hex=values))
    require(len(raw) <= 2048 + 26 * len(frame.words), "original JSON record byte bound")
    return raw
