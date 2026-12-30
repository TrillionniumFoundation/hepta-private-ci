"""PixelHelp reader. Stdlib, no TensorFlow, no network. Evaluation files stay local."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
SOURCE = 'google-research-datasets/seq2act'
COMMIT = '133daa81b4007a2a7338692ca0968d8c43790bd6'
SLOTS = 93
DEV = 9
HELD = tuple(range(9))


def _crc_entry(n):
    for _ in range(8):
        n = (n >> 1) ^ (0x82F63B78 if n & 1 else 0)
    return n


_TABLE = tuple(map(_crc_entry, range(256)))


def _masked_crc32c(data):
    c = 0xffffffff
    for byte in data:
        c = _TABLE[(c ^ byte) & 255] ^ (c >> 8)
    c ^= 0xffffffff
    return (((c >> 15) | (c << 17)) + 0xa282ead8) & 0xffffffff


def frames(blob):
    """Validate both CRC32C values and the full little-endian TFRecord framing."""
    data = memoryview(blob)
    cursor = 0
    while cursor < len(data):
        if len(data) - cursor < 16:
            raise ValueError("short TFRecord header")
        n, crc = struct.unpack_from("<QI", data, cursor)
        if crc != _masked_crc32c(data[cursor:cursor+8]):
            raise ValueError("bad length CRC")
        end = cursor + 12 + n
        if end + 4 > len(data):
            raise ValueError("short TFRecord body")
        record = data[cursor+12:end]
        if struct.unpack_from("<I", data, end)[0] != _masked_crc32c(record):
            raise ValueError("bad payload CRC")
        yield record
        cursor = end + 4


def _uvarint(raw, pos):
    value = 0
    for shift in range(0, 70, 7):
        if pos >= len(raw):
            raise ValueError("truncated varint")
        byte = raw[pos]
        pos += 1
        if shift == 63 and byte > 1:
            raise ValueError("varint overflow")
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
    raise ValueError("malformed varint")


def _fields(raw):
    """Length-delimited fields used by the Example schema, including packed arrays."""
    pos = 0
    while pos < len(raw):
        key, pos = _uvarint(raw, pos)
        if key < 8 or key & 7 != 2:
            raise ValueError("unexpected protobuf field")
        size, pos = _uvarint(raw, pos)
        if size > len(raw) - pos:
            raise ValueError("truncated field")
        yield key >> 3, raw[pos:pos+size]
        pos += size


def _only(raw):
    ((field, value),) = _fields(raw)
    return field, value


def _values(feature, expected):
    kind, packed = _only(feature)
    if kind != expected:
        raise ValueError("feature type mismatch")
    out = []
    for field, data in _fields(packed):
        if field != 1:
            raise ValueError("bad repeated field")
        if kind == 1:
            out.append(bytes(data).decode("utf-8"))
        elif kind == 2:
            if len(data) % 4:
                raise ValueError("bad float array")
            out.extend(struct.unpack(f"<{len(data)//4}f", data))
        elif kind == 3:
            pos = 0
            while pos < len(data):
                n, pos = _uvarint(data, pos)
                out.append(n - (1 << 64) if n >= 1 << 63 else n)
    return out


_OBS = dict(instruction_str=1, ui_obj_str_seq=1, ui_obj_type_id_seq=3,
            ui_obj_clickable_seq=3, ui_obj_cord_x_seq=2, ui_obj_cord_y_seq=2)
_GOLD = dict(verb_id_seq=3, ui_target_id_seq=3)


def _example(raw, requested):
    tag, features = _only(raw)
    if tag != 1:
        raise ValueError("expected tensorflow.Example")
    selected = {}
    for tag, entry in _fields(features):
        if tag != 1:
            raise ValueError("bad features field")
        fields = dict(_fields(entry))
        key = bytes(fields[1]).decode("utf-8")
        if key in requested:
            if key in selected:
                raise ValueError("duplicate feature")
            selected[key] = _values(fields[2], requested[key])
    if selected.keys() != requested.keys():
        raise ValueError("features missing")
    return selected


def observation(raw):
    """Extract only screen-side data. Step count is derived from object rows."""
    f = _example(raw, _OBS)
    (instruction,) = f["instruction_str"]
    ty, text = f["ui_obj_type_id_seq"], f["ui_obj_str_seq"]
    click = f["ui_obj_clickable_seq"]
    xs, ys = f["ui_obj_cord_x_seq"], f["ui_obj_cord_y_seq"]
    n = len(ty)
    if (not n or n % SLOTS or len(text) != n or len(click) != n or
            len(xs) != 2*n or len(ys) != 2*n):
        raise ValueError("inconsistent UI arrays")
    screens = []
    for start in range(0, n, SLOTS):
        screen = []
        for index in range(SLOTS):
            j = start + index
            if ty[j] == -1:
                continue
            x, y = xs[2*j:2*j+2], ys[2*j:2*j+2]
            if not all(map(math.isfinite, x+y)) or click[j] not in (0, 1):
                raise ValueError("bad UI values")
            screen.append(dict(index=index, text=text[j], type=ty[j],
                               clickable=bool(click[j]), x=x, y=y))
        screens.append(screen)
    return dict(instruction=instruction, screens=screens)


def references(raw):
    """Only the scorer calls this function, after predictions are finalized."""
    f = _example(raw, _GOLD)
    return list(zip(f["verb_id_seq"], f["ui_target_id_seq"], strict=True))


def fingerprint(path):
    blob = path.read_bytes()
    return dict(bytes=len(blob),
                git_blob=hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest(),
                sha256=hashlib.sha256(blob).hexdigest(),
                records=sum(1 for _ in frames(blob)))


def records(directory, index):
    path = Path(directory) / f"pixel_help_{index}.tfrecord"
    digest = json.loads((HERE / "pixel_manifest.json").read_text(encoding="utf-8"))
    if digest["commit"] != COMMIT or digest["repository"] != SOURCE:
        raise ValueError("wrong source version")
    raw = path.read_bytes()
    meta = digest["files"][path.name]
    if len(raw) != meta["bytes"] or hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise ValueError("shard checksum mismatch")
    return frames(raw)


def development(directory):
    items = [observation(record) for record in records(directory, DEV)]
    output = Path(directory)/"dev9.json"
    with output.open('x', encoding="utf-8") as sink:
        json.dump(items, sink, ensure_ascii=False, separators=(",",":"))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    development(parser.parse_args().directory)
