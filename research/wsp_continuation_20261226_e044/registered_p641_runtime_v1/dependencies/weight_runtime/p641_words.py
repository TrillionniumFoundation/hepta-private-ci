"""Fixed original-E6 F64 word profile; all scalar arithmetic stays on the host.

P641 changes actual binary64 words of the existing network. The HIA kernel
only validates and replaces integer word encodings. This module binds the
network buffer back to a complete gzip checkpoint and an exact saved-word
radius; it is not a native Actor or a native model-quality evaluator.
"""
import copy
from fractions import Fraction
import gzip
import hashlib
import json
import math
import struct

WORD_COUNT = 4324
BUFFER_BYTES = 34592
ALLOWED = tuple(range(4128, 4272)) + tuple(range(4320, 4323))
ALLOWED_SET = frozenset(ALLOWED)
FUNCTION = "patch_head147_f64"
ABI_LIMIT = 65536
PROFILE_SCHEMA = "hepta.weight.original-e6-head147-f64-word-profile.v1"
BASE_CHECKPOINT = {"bytes": 172222, "sha256": "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"}
EXPONENT = 0x7ff0000000000000


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def decode(raw):
    model = json.loads(gzip.decompress(raw))
    if model.get("schema") != "joint-policy-v1" or model.get("head_dimensions") != [85, 48, 4]:
        raise ValueError("fixed original E6 checkpoint shape required")
    net = model["network"]
    for name, rows, columns in (("w1", 48, 85), ("w2", 4, 48)):
        if type(net[name]) is not list or len(net[name]) != rows:
            raise ValueError("unexpected network row count")
        if any(type(row) is not list or len(row) != columns for row in net[name]):
            raise ValueError("unexpected network column count")
    if len(net["b1"]) != 48 or len(net["b2"]) != 4:
        raise ValueError("unexpected bias extent")
    network_bytes(model)
    return model


def network_bytes(model):
    net = model["network"]
    values = [v for row in net["w1"] for v in row] + list(net["b1"])
    values += [v for row in net["w2"] for v in row] + list(net["b2"])
    if len(values) != WORD_COUNT or any(type(v) not in (float, int) or not math.isfinite(v) for v in values):
        raise ValueError("finite original 4324-word network required")
    return struct.pack("<" + "d" * WORD_COUNT, *values)


def finite_words(payload):
    return len(payload) == BUFFER_BYTES and all((w & EXPONENT) != EXPONENT for (w,) in struct.iter_unpack("<Q", payload))


def records(before, after):
    if not finite_words(before) or not finite_words(after):
        raise ValueError("finite complete binary64 network buffers required")
    rows = []
    for index, ((old,), (new,)) in enumerate(zip(struct.iter_unpack("<Q", before), struct.iter_unpack("<Q", after))):
        if old != new:
            if index not in ALLOWED_SET:
                raise ValueError("edit changes a protected original E6 word")
            rows.append((index, old, new))
    return rows


def patch(before, after):
    rows = records(before, after)
    return struct.pack("<4sII", b"P641", len(rows), WORD_COUNT) + b"".join(struct.pack("<IQQ", *row) for row in rows)


def reference(patch_bytes, payload):
    """Independent byte specification; rejection returns the untouched buffer."""
    if len(patch_bytes) < 12:
        return 10, payload
    magic, count, words = struct.unpack_from("<4sII", patch_bytes)
    if magic != b"P641" or count > 147 or words != WORD_COUNT or len(payload) != BUFFER_BYTES or len(patch_bytes) != 12 + count * 20:
        return 10, payload
    if not finite_words(payload):
        return 11, payload
    rows, previous = [], -1
    for position in range(count):
        index, old, new = struct.unpack_from("<IQQ", patch_bytes, 12 + 20 * position)
        if index <= previous or index not in ALLOWED_SET:
            return 12, payload
        if struct.unpack_from("<Q", payload, 8 * index)[0] != old:
            return 13, payload
        if (new & EXPONENT) == EXPONENT:
            return 11, payload
        rows.append((index, new)); previous = index
    result = bytearray(payload)
    for index, new in rows:
        struct.pack_into("<Q", result, 8 * index, new)
    return 0, bytes(result)


def protected(model):
    value = copy.deepcopy(model)
    value["network"]["w2"][:3] = ["EDITABLE"] * 3
    value["network"]["b2"][:3] = ["EDITABLE"] * 3
    return canonical(value)


def protected_network_words(payload):
    return b"".join(payload[8*i:8*(i+1)] for i in range(WORD_COUNT) if i not in ALLOWED_SET)


def non_network_fields(model):
    return canonical({key:value for key,value in model.items() if key != "network"})


def fixed_checkpoint_gzip(payload):
    """Preserve the prior container's mtime=0, level=9 and OS=3 convention.

    Python changed gzip.compress's OS byte across interpreter versions. All
    other header fields must already match this finite profile. The complete
    normalized object, including deflate bytes, still requires its fixed SHA.
    """
    encoded = gzip.compress(payload, compresslevel=9, mtime=0)
    if not (len(encoded) >= 18 and encoded[:2] == b"\x1f\x8b" and encoded[2] == 8
            and encoded[3] == 0 and encoded[4:8] == b"\0" * 4 and encoded[8] == 2
            and encoded[9] in (3, 255)):
        raise ValueError("unexpected gzip header for fixed original-E6 materialization")
    normalized = encoded[:9] + b"\x03" + encoded[10:]
    if gzip.decompress(normalized) != payload:
        raise AssertionError("container normalization changed complete model bytes")
    return normalized, {"format": "gzip mtime=0 level=9 OS=3",
                        "raw_header_hex": encoded[:10].hex(), "fixed_header_hex": normalized[:10].hex(),
                        "raw_container": pin(encoded), "fixed_container": pin(normalized),
                        "complete_decompressed_bytes_equal": True}


def materialize(before_raw, actual_native_payload, radius):
    """Use actual returned native words, not a precomputed checkpoint shortcut."""
    if pin(before_raw) != BASE_CHECKPOINT:
        raise ValueError("this profile admits only the original complete E6 checkpoint")
    before = decode(before_raw)
    original = network_bytes(before)
    changed = records(original, actual_native_payload)
    radius = Fraction(radius)
    if radius <= 0:
        raise ValueError("positive exact radius required")
    squared = Fraction(0)
    for index in ALLOWED:
        old = struct.unpack_from("<d", original, 8 * index)[0]
        new = struct.unpack_from("<d", actual_native_payload, 8 * index)[0]
        squared += (Fraction(new) - Fraction(old)) ** 2
    if squared > radius * radius:
        raise ValueError("actual saved F64 words exceed the exact host radius")
    if actual_native_payload == original:
        output = before_raw
        container = {"format": "original gzip byte passthrough", "raw_header_hex": before_raw[:10].hex(),
                     "fixed_header_hex": before_raw[:10].hex(), "raw_container": pin(before_raw),
                     "fixed_container": pin(before_raw), "complete_decompressed_bytes_equal": True}
    else:
        updated = copy.deepcopy(before)
        for index, _, new_bits in changed:
            value = struct.unpack("<d", struct.pack("<Q", new_bits))[0]
            if index < 4320:
                row, col = divmod(index - 4128, 48)
                updated["network"]["w2"][row][col] = value
            else:
                updated["network"]["b2"][index - 4320] = value
        if protected(updated) != protected(before):
            raise AssertionError("non-editable checkpoint fields changed")
        output, container = fixed_checkpoint_gzip(canonical(updated))
    decoded = decode(output)
    if network_bytes(decoded) != actual_native_payload or protected(decoded) != protected(before):
        raise AssertionError("full checkpoint does not contain the actual native words")
    unchanged_words = protected_network_words(original)
    if len(unchanged_words) != 4177 * 8 or protected_network_words(actual_native_payload) != unchanged_words:
        raise AssertionError("protected network word identity differs")
    if non_network_fields(decoded) != non_network_fields(before):
        raise AssertionError("non-network fields changed")
    return output, {"schema": PROFILE_SCHEMA, "before": pin(before_raw), "after": pin(output),
                    "before_network": pin(original), "actual_native_network": pin(actual_native_payload),
                    "changed_words": len(changed), "actual_norm_squared": str(squared),
                    "radius_squared": str(radius * radius), "protected_fields": pin(protected(before)),
                    "protected_network_words": pin(unchanged_words), "protected_network_word_count": 4177,
                    "non_network_fields": pin(non_network_fields(before)),
                    "gzip_container": container,
                    "native_math_scope": "integer replacement of real F64 words",
                    "host_math_scope": "exact radius, gzip materialization; no quality evaluation"}


def restore(current_raw, before_raw, receipt, actual_inverse_payload):
    if pin(current_raw) != receipt["after"] or pin(before_raw) != receipt["before"]:
        raise ValueError("stale candidate or wrong before checkpoint")
    if pin(before_raw) != BASE_CHECKPOINT or network_bytes(decode(before_raw)) != actual_inverse_payload:
        raise ValueError("actual native inverse did not restore the complete original network")
    return before_raw
