"""Version-bound host codec for registered E6 checkpoints.

This module accepts returned word buffers; it does not authenticate their
execution origin, evaluate model quality, publish a model revision, or run HIA.
Those responsibilities remain with the runtime transaction and evaluator.
"""
from dataclasses import dataclass, field
from fractions import Fraction
import copy
import gzip
import hashlib
import json
import math
import re
import struct
import zlib


SCHEMA = "hepta.weight.registered-e6-host-codec.v1"
LAYOUT = "e6-json-f64-85x48x4-head147-v1"
WORD_COUNT = 4324
BUFFER_BYTES = WORD_COUNT * 8
ALLOWED = tuple(range(4128, 4272)) + tuple(range(4320, 4323))
ALLOWED_SET = frozenset(ALLOWED)
MAX_COMPRESSED_BYTES = 2 * 1024**2
MAX_JSON_BYTES = 8 * 1024**2
MAX_DEPTH = 24
MAX_NODES = 1_000_000
EXPONENT = 0x7FF0000000000000


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _sha(value):
    _require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value),
             "expected lowercase SHA256 identity")
    return value


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value, "duplicate JSON object key")
        value[key] = item
    return value


def _finite_float(token):
    value = float(token)
    _require(math.isfinite(value), "nonfinite JSON number")
    return value


def _integer(token):
    _require(len(token) <= 310, "JSON integer token exceeds bounded profile")
    return int(token)


def _constant(_token):
    raise ValueError("nonstandard nonfinite JSON constant")


def decode_checkpoint(raw):
    """Decode one bounded gzip member, rejecting trailing members/data."""
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_COMPRESSED_BYTES,
             "compressed checkpoint extent")
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        plain = inflater.decompress(raw, MAX_JSON_BYTES + 1)
    except zlib.error as exc:
        raise ValueError("invalid gzip member or CRC") from exc
    _require(len(plain) <= MAX_JSON_BYTES and inflater.eof
             and not inflater.unconsumed_tail and not inflater.unused_data,
             "bounded complete single gzip member required")
    try:
        model = json.loads(plain.decode("utf-8"), object_pairs_hook=_unique_object,
                           parse_constant=_constant, parse_float=_finite_float,
                           parse_int=_integer)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("invalid bounded UTF-8 JSON") from exc
    stack, nodes = [(model, 0)], 0
    while stack:
        value, depth = stack.pop()
        nodes += 1
        _require(depth <= MAX_DEPTH and nodes <= MAX_NODES,
                 "checkpoint JSON structural bound")
        if type(value) is dict:
            stack.extend((v, depth + 1) for v in value.values())
        elif type(value) is list:
            stack.extend((v, depth + 1) for v in value)
    _require(type(model) is dict and model.get("schema") == "joint-policy-v1",
             "registered E6 schema")
    dims = model.get("head_dimensions")
    _require(type(dims) is list and len(dims) == 3
             and all(type(v) is int for v in dims) and dims == [85, 48, 4],
             "registered E6 dimensions")
    net = model.get("network")
    _require(type(net) is dict, "network object")
    for name, rows, columns in (("w1", 48, 85), ("w2", 4, 48)):
        matrix = net.get(name)
        _require(type(matrix) is list and len(matrix) == rows
                 and all(type(row) is list and len(row) == columns for row in matrix),
                 "network matrix extent: " + name)
    for name, count in (("b1", 48), ("b2", 4)):
        _require(type(net.get(name)) is list and len(net[name]) == count,
                 "network bias extent: " + name)
    network_words(model)
    return model


def network_words(model):
    net = model["network"]
    values = [v for row in net["w1"] for v in row] + net["b1"]
    values += [v for row in net["w2"] for v in row] + net["b2"]
    _require(len(values) == WORD_COUNT, "network scalar count")
    converted = []
    for value in values:
        _require(type(value) in (int, float), "real network scalar; bool forbidden")
        try:
            number = float(value)
        except (OverflowError, ValueError) as exc:
            raise ValueError("network scalar not representable as finite F64") from exc
        _require(math.isfinite(number), "finite network scalar")
        converted.append(number)
    return struct.pack("<4324d", *converted)


def _protected(model):
    value = copy.deepcopy(model)
    value["network"]["w2"][:3] = ["REGISTERED_EDITABLE"] * 3
    value["network"]["b2"][:3] = ["REGISTERED_EDITABLE"] * 3
    return canonical(value)


def _finite_words(raw):
    _require(type(raw) is bytes and len(raw) == BUFFER_BYTES,
             "complete returned network buffer extent")
    _require(all((v & EXPONENT) != EXPONENT for (v,) in struct.iter_unpack("<Q", raw)),
             "returned network words must be finite F64")


@dataclass(frozen=True)
class RegisteredSnapshot:
    model_revision: str
    checkpoint_sha256: str
    maximum_radius: Fraction
    profile_id: str
    checkpoint: bytes = field(repr=False)
    network: bytes = field(repr=False)
    protected: bytes = field(repr=False)


def register_snapshot(raw, *, model_revision, expected_checkpoint_sha256,
                      maximum_radius):
    """Bind caller-approved bytes/revision/budget; identity is not authorization."""
    _require(type(model_revision) is str
             and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,127}", model_revision),
             "bounded explicit model revision")
    _sha(expected_checkpoint_sha256)
    _require(type(raw) is bytes and 0 < len(raw) <= MAX_COMPRESSED_BYTES
             and hashlib.sha256(raw).hexdigest() == expected_checkpoint_sha256,
             "checkpoint differs from caller-approved identity")
    _require(type(maximum_radius) is Fraction and maximum_radius > 0
             and maximum_radius.numerator.bit_length() <= 4096
             and maximum_radius.denominator.bit_length() <= 4096,
             "positive bounded exact registered radius")
    model = decode_checkpoint(raw)
    network, protected = network_words(model), _protected(model)
    descriptor = {"schema": SCHEMA, "layout": LAYOUT,
                  "model_revision": model_revision, "checkpoint": pin(raw),
                  "network": pin(network), "protected_fields": pin(protected),
                  "maximum_radius": str(maximum_radius),
                  "mutable_indices": list(ALLOWED)}
    identity = hashlib.sha256(canonical(descriptor)).hexdigest()
    return RegisteredSnapshot(model_revision, expected_checkpoint_sha256,
                              maximum_radius, identity, raw, network, protected)


def _bound(snapshot, expected_model_revision, expected_profile_id):
    _require(type(snapshot) is RegisteredSnapshot, "registered snapshot type")
    _require(expected_model_revision == snapshot.model_revision
             and expected_profile_id == snapshot.profile_id,
             "stale model revision or profile identity")
    rebuilt = register_snapshot(snapshot.checkpoint, model_revision=snapshot.model_revision,
                                expected_checkpoint_sha256=snapshot.checkpoint_sha256,
                                maximum_radius=snapshot.maximum_radius)
    _require(rebuilt == snapshot, "inconsistent registered snapshot")
    return snapshot


def _change(snapshot, returned_words):
    _finite_words(returned_words)
    changed = []
    for index, ((old,), (new,)) in enumerate(zip(struct.iter_unpack("<Q", snapshot.network),
                                                struct.iter_unpack("<Q", returned_words))):
        if old != new:
            _require(index in ALLOWED_SET, "returned buffer changes protected network word")
            changed.append((index, old, new))
    squared = sum(((Fraction(struct.unpack_from("<d", returned_words, i * 8)[0])
                    - Fraction(struct.unpack_from("<d", snapshot.network, i * 8)[0])) ** 2
                   for i in ALLOWED), Fraction())
    _require(squared <= snapshot.maximum_radius ** 2,
             "actual returned F64 difference exceeds registered exact radius")
    return changed, squared


def make_p641_patch(snapshot, returned_words, *, expected_model_revision,
                    expected_profile_id):
    """Produce the existing integer-word ABI for this registered preimage."""
    _bound(snapshot, expected_model_revision, expected_profile_id)
    rows, _ = _change(snapshot, returned_words)
    return struct.pack("<4sII", b"P641", len(rows), WORD_COUNT) + b"".join(
        struct.pack("<IQQ", *row) for row in rows)


def _encode(model):
    plain = canonical(model)
    _require(len(plain) <= MAX_JSON_BYTES, "materialized JSON extent")
    raw = gzip.compress(plain, compresslevel=9, mtime=0)
    _require(raw[:9] == b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02"
             and raw[9] in (3, 255), "unexpected deterministic gzip header")
    return raw[:9] + b"\x03" + raw[10:]


def materialize_candidate(snapshot, returned_words, *, expected_model_revision,
                          expected_profile_id):
    """Build a quarantined candidate from returned words; never publish/adopt."""
    _bound(snapshot, expected_model_revision, expected_profile_id)
    changed, squared = _change(snapshot, returned_words)
    if not changed:
        output = snapshot.checkpoint
    else:
        model = decode_checkpoint(snapshot.checkpoint)
        for index, _old, new in changed:
            value = struct.unpack("<d", struct.pack("<Q", new))[0]
            if index < 4320:
                row, col = divmod(index - 4128, 48)
                model["network"]["w2"][row][col] = value
            else:
                model["network"]["b2"][index - 4320] = value
        _require(_protected(model) == snapshot.protected, "protected JSON semantics changed")
        output = _encode(model)
    reloaded = decode_checkpoint(output)
    _require(network_words(reloaded) == returned_words
             and _protected(reloaded) == snapshot.protected,
             "saved checkpoint does not exactly represent returned words")
    receipt = {"schema": SCHEMA, "layout": LAYOUT, "profile_id": snapshot.profile_id,
               "model_revision": snapshot.model_revision,
               "before_checkpoint": pin(snapshot.checkpoint), "candidate_checkpoint": pin(output),
               "before_network": pin(snapshot.network), "returned_network": pin(returned_words),
               "protected_fields": pin(snapshot.protected), "protected_words": WORD_COUNT - len(ALLOWED),
               "changed_words": len(changed), "actual_squared_difference": str(squared),
               "registered_radius_squared": str(snapshot.maximum_radius ** 2),
               "unchanged_container_passthrough": not changed,
               "scope": "host codec; returned-buffer origin is not authenticated here",
               "model_quality_evaluated": False, "model_revision_published": False}
    return output, receipt


def restore_candidate_bytes(snapshot, current_raw, receipt, returned_inverse_words, *,
                            expected_model_revision, expected_profile_id,
                            expected_current_checkpoint_sha256):
    """Restore exact registered bytes after an unadopted candidate is rejected.

    The transaction must supply its current-candidate identity and actual inverse
    buffer. This codec neither obtains that evidence nor commits a live model CAS.
    """
    _bound(snapshot, expected_model_revision, expected_profile_id)
    _sha(expected_current_checkpoint_sha256)
    _require(type(current_raw) is bytes and 0 < len(current_raw) <= MAX_COMPRESSED_BYTES
             and hashlib.sha256(current_raw).hexdigest() == expected_current_checkpoint_sha256,
             "stale candidate checkpoint identity")
    current_words = network_words(decode_checkpoint(current_raw))
    rebuilt, expected_receipt = materialize_candidate(
        snapshot, current_words, expected_model_revision=expected_model_revision,
        expected_profile_id=expected_profile_id)
    _require(rebuilt == current_raw and type(receipt) is dict
             and canonical(receipt) == canonical(expected_receipt),
             "candidate is not the bound materialization or receipt differs")
    _finite_words(returned_inverse_words)
    _require(returned_inverse_words == snapshot.network,
             "returned inverse does not exactly restore registered network")
    return snapshot.checkpoint
