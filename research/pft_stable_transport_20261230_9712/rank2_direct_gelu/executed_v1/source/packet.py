"""Bounded, byte-bound research packets; not a production HIA transport API.

Encoders perform structural/binding checks, never rank-2 reconstruction.
The supplied final_fields are a declaration verified by every decoder.
Each rank-2 materialize/decode performs exactly one reconstruction.
"""
import ctypes
import hashlib
import json
import math
import struct
import sys
import numpy as np

MAGIC = b"HPR2PKT1"
MAX_HEADER = 32768
MAX_PACKET = 8 * 1024 * 1024
MAX_DIM = 768
FIELDS = ("base_w1", "base_b1", "a1", "b1", "base_w3", "base_b3",
          "a3", "b3", "base_ln_weight", "base_ln_bias")
SCHEMA = "hepta.rank2.reference_packet.v1"
ARITHMETIC = "binary64_mul_mul_add_add_then_binary32_rne_no_fma_v1"
HEADER_KEYS = {"schema", "kind", "parent_id", "parent_fields", "final_fields",
               "d", "m", "sections", "endianness", "rounding", "arithmetic"}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("complete lowercase SHA256 required")


def _environment():
    if sys.byteorder != "little" or sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
        raise ValueError("little-endian IEEE binary64 Python required")
    try:
        getround = ctypes.CDLL(None).fegetround
        getround.restype = ctypes.c_int
        getround.argtypes = []
        if getround() != 0:
            raise ValueError("round-to-nearest-ties-to-even required")
    except (AttributeError, OSError) as error:
        raise ValueError("rounding mode cannot be verified") from error
    ties = np.array([1.0 + 2.0**-24, 1.0 + 3.0 * 2.0**-24], dtype=np.float64).astype(np.float32)
    sub = np.array([2.0**-149], dtype=np.float64).astype(np.float32)
    sub64 = np.multiply(np.float64(2.0**-1022), np.float64(0.5))
    if (not np.array_equal(ties.view(np.uint32), [0x3f800000, 0x3f800002])
            or int(sub.view(np.uint32)[0]) != 1 or float(sub64) != 2.0**-1023):
        raise ValueError("IEEE RNE and gradual underflow checks failed")


def _array(value, dtype, shape, label):
    if not isinstance(value, np.ndarray) or value.dtype != np.dtype(dtype) or value.shape != shape:
        raise ValueError("invalid array shape/dtype: " + label)
    if not np.isfinite(value).all():
        raise ValueError("nonfinite array: " + label)


def _parent(parent):
    if type(parent) is not dict or set(parent) != set(FIELDS):
        raise ValueError("exact ten-field parent roster required")
    w = parent["base_w1"]
    if not isinstance(w, np.ndarray) or w.ndim != 2 or w.shape[0] != w.shape[1]:
        raise ValueError("square physical body required")
    d = w.shape[0]
    if not 5 <= d <= MAX_DIM:
        raise ValueError("dimension outside bounded research scope")
    shapes = {"base_w1": (d, d), "base_b1": (d,), "base_w3": (d,),
              "base_b3": (1,), "base_ln_weight": (d,), "base_ln_bias": (d,)}
    for a, b, outputs in [("a1", "b1", 4), ("a3", "b3", 1)]:
        x = parent[a]
        if not isinstance(x, np.ndarray) or x.ndim != 2 or not 1 <= x.shape[0] <= d:
            raise ValueError("invalid LoRA factor: " + a)
        shapes[a], shapes[b] = (x.shape[0], d), (outputs, x.shape[0])
    for name in FIELDS:
        _array(parent[name], "<f4", shapes[name], name)
    return d


def _rows(rows, d):
    if (not isinstance(rows, np.ndarray) or rows.dtype != np.dtype("<i8")
            or rows.ndim != 1 or not 1 <= rows.size <= d - 4):
        raise ValueError("bounded I64 row vector required")
    if rows[0] < 4 or rows[-1] >= d or np.any(rows[1:] <= rows[:-1]):
        raise ValueError("rows must be unique, ascending, >=4 and <d")
    return rows.size


def _same(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes(order="C") == b.tobytes(order="C")


def _head(parent, rows, head, d):
    _array(head, "<f4", (d,), "head")
    mask = np.ones(d, dtype=bool)
    mask[rows] = False
    if not _same(head[mask], parent["base_w3"][mask]):
        raise ValueError("nonselected head bytes changed")


def _record(value):
    raw = value.tobytes(order="C")
    return {"shape": list(value.shape), "dtype": value.dtype.str,
            "bytes": len(raw), "sha256": _sha(raw)}


def _records(fields):
    return {name: _record(fields[name]) for name in FIELDS}


def _preserved(parent, final, rows):
    if _parent(final) != _parent(parent):
        raise ValueError("final dimension mismatch")
    for name in FIELDS:
        if name not in ("base_w1", "base_w3") and not _same(parent[name], final[name]):
            raise ValueError("fixed field changed: " + name)
    mask = np.ones(parent["base_w3"].shape, dtype=bool)
    mask[rows] = False
    for name in ("base_w1", "base_w3"):
        if not _same(parent[name][mask], final[name][mask]):
            raise ValueError("nonselected bytes changed: " + name)


def _rank_inputs(parent, rows, left, right, head):
    _environment()
    d = _parent(parent)
    m = _rows(rows, d)
    _head(parent, rows, head, d)
    _array(left, "<f8", (d, 2), "left")
    _array(right, "<f8", (m, 2), "right")
    return d, m


def _materialize(parent, rows, left, right, head, mode):
    d, m = _rank_inputs(parent, rows, left, right, head)
    try:
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            if mode == "vector":
                p0 = np.multiply(left[:, 0, None], right[None, :, 0])
                p1 = np.multiply(left[:, 1, None], right[None, :, 1])
                delta = np.add(p0, p1)
                selected = np.add(parent["base_w1"][rows].astype(np.float64), delta.T).astype(np.float32)
            elif mode == "scalar":
                selected = np.empty((m, d), dtype=np.float32)
                for j, row in enumerate(rows):
                    for i in range(d):
                        p0 = float(left[i, 0]) * float(right[j, 0])
                        p1 = float(left[i, 1]) * float(right[j, 1])
                        delta = p0 + p1
                        total = float(parent["base_w1"][row, i]) + delta
                        if not all(math.isfinite(x) for x in (p0, p1, delta, total)):
                            raise ValueError("nonfinite scalar intermediate")
                        selected[j, i] = np.float32(total)
            else:
                raise ValueError("unknown decoding mode")
    except FloatingPointError as error:
        raise ValueError("nonfinite arithmetic or F32 overflow") from error
    _array(selected, "<f4", (m, d), "reconstructed selected body")
    final = {name: parent[name].copy(order="C") for name in FIELDS}
    final["base_w1"][rows] = selected
    final["base_w3"] = head.copy(order="C")
    _preserved(parent, final, rows)
    return final


def materialize_rank2(parent, rows, left, right, new_head):
    return _materialize(parent, rows, left, right, new_head, "vector")


def _dense(parent, rows, selected, head):
    _environment()
    d = _parent(parent)
    m = _rows(rows, d)
    _head(parent, rows, head, d)
    _array(selected, "<f4", (m, d), "selected body")
    final = {name: parent[name].copy(order="C") for name in FIELDS}
    final["base_w1"][rows] = selected
    final["base_w3"] = head.copy(order="C")
    _preserved(parent, final, rows)
    return final


def _parent_id(value):
    if type(value) is not str or not value or len(value.encode("utf-8")) > 256:
        raise ValueError("bounded nonempty parent_id required")


def _encode(parent, parent_id, rows, sections, final_fields, kind):
    _parent_id(parent_id)
    d = _parent(parent)
    m = _rows(rows, d)
    _preserved(parent, final_fields, rows)
    if not _same(final_fields["base_w3"], sections[-1][1]):
        raise ValueError("supplied final head differs from section")
    header = {"schema": SCHEMA, "kind": kind, "parent_id": parent_id,
              "parent_fields": _records(parent), "final_fields": _records(final_fields),
              "d": d, "m": m, "endianness": "little", "rounding": "RNE",
              "arithmetic": ARITHMETIC,
              "sections": [dict(name=name, **_record(a)) for name, a in sections]}
    raw = _canonical(header)
    if len(raw) > MAX_HEADER:
        raise ValueError("header exceeds bound")
    packet = MAGIC + struct.pack("<I", len(raw)) + raw + b"".join(a.tobytes(order="C") for _, a in sections)
    if len(packet) > MAX_PACKET:
        raise ValueError("packet exceeds bound")
    return packet


def encode_rank2(parent, parent_id, rows, left, right, new_head, final_fields):
    _rank_inputs(parent, rows, left, right, new_head)
    sections = [("rows", rows), ("left", left), ("right", right), ("head", new_head)]
    return _encode(parent, parent_id, rows, sections, final_fields, "rank2")


def encode_dense(parent, parent_id, rows, new_selected_w1, new_head, final_fields):
    _environment()
    d = _parent(parent)
    m = _rows(rows, d)
    _head(parent, rows, new_head, d)
    _array(new_selected_w1, "<f4", (m, d), "selected body")
    _preserved(parent, final_fields, rows)
    if not _same(final_fields["base_w1"][rows], new_selected_w1):
        raise ValueError("supplied final body differs from dense section")
    sections = [("rows", rows), ("selected_w1", new_selected_w1), ("head", new_head)]
    return _encode(parent, parent_id, rows, sections, final_fields, "dense")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate header key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def decode_packet(packet, parent, parent_id, expected_packet_sha, mode="vector"):
    _environment()
    _parent_id(parent_id)
    _digest(expected_packet_sha)
    if mode not in ("vector", "scalar"):
        raise ValueError("unknown decoding mode")
    if type(packet) is not bytes or not 12 <= len(packet) <= MAX_PACKET:
        raise ValueError("bounded immutable packet bytes required")
    if _sha(packet) != expected_packet_sha or packet[:8] != MAGIC:
        raise ValueError("packet identity or magic mismatch")
    size = struct.unpack("<I", packet[8:12])[0]
    if not 1 <= size <= MAX_HEADER or 12 + size > len(packet):
        raise ValueError("invalid bounded header size")
    raw = packet[12:12 + size]
    try:
        header = json.loads(raw.decode("ascii"), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
        if _canonical(header) != raw:
            raise ValueError("header is not canonical JSON")
    except (UnicodeError, RecursionError, TypeError) as error:
        raise ValueError("invalid header encoding") from error
    if type(header) is not dict or set(header) != HEADER_KEYS:
        raise ValueError("exact header roster required")
    if (header["schema"] != SCHEMA or header["kind"] not in ("rank2", "dense")
            or header["parent_id"] != parent_id or header["endianness"] != "little"
            or header["rounding"] != "RNE" or header["arithmetic"] != ARITHMETIC):
        raise ValueError("header contract mismatch")
    d = _parent(parent)
    m = header["m"]
    if type(header["d"]) is not int or header["d"] != d or type(m) is not int or not 1 <= m <= d - 4:
        raise ValueError("invalid bound dimensions")
    if _canonical(header["parent_fields"]) != _canonical(_records(parent)):
        raise ValueError("stale or mismatched parent fields")
    spec = [("rows", "<i8", (m,))]
    spec += [("left", "<f8", (d, 2)), ("right", "<f8", (m, 2))] if header["kind"] == "rank2" else [("selected_w1", "<f4", (m, d))]
    spec += [("head", "<f4", (d,))]
    if type(header["sections"]) is not list or len(header["sections"]) != len(spec):
        raise ValueError("exact section roster required")
    pos = 12 + size
    expected_bytes = sum(math.prod(shape) * np.dtype(dtype).itemsize for _, dtype, shape in spec)
    if pos + expected_bytes != len(packet):
        raise ValueError("exact packet length required")
    arrays = {}
    for descriptor, (name, dtype, shape) in zip(header["sections"], spec):
        count = math.prod(shape)
        array = np.frombuffer(packet, dtype=dtype, count=count, offset=pos).reshape(shape).copy()
        expected = dict(name=name, **_record(array))
        if _canonical(descriptor) != _canonical(expected):
            raise ValueError("section identity/shape/roster mismatch: " + name)
        pos += array.nbytes
        arrays[name] = array
    if header["kind"] == "rank2":
        final = _materialize(parent, arrays["rows"], arrays["left"], arrays["right"], arrays["head"], mode)
    else:
        final = _dense(parent, arrays["rows"], arrays["selected_w1"], arrays["head"])
    if _canonical(header["final_fields"]) != _canonical(_records(final)):
        raise ValueError("exact final ten-field bytes mismatch")
    return final
