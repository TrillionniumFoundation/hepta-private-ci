"""Offline Google AndroidControl GZIP/TFRecord reader. No device or network calls.

Use observations() in the data preparer and supply one returned dict at a time
to the policy. Keep source, task boundaries and references on the scoring side.
"""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import zlib

MAX_FRAME = 256 << 20
CHUNK = 1 << 20


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _entry(value):
    for _ in range(8):
        value = (value >> 1) ^ (0x82F63B78 if value & 1 else 0)
    return value


_CRC = tuple(map(_entry, range(256)))


def crc32c(data):
    table, crc = _CRC, 0xFFFFFFFF
    for byte in data:
        crc = table[(crc ^ byte) & 255] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def masked(data):
    crc = crc32c(data)
    return (((crc >> 15) | (crc << 17)) + 0xA282EAD8) & 0xFFFFFFFF


def records(src, allow_prefix, stats):
    """One member. A truncated gzip prefix is opt-in. Never skip a bad CRC."""
    z, data, total = zlib.decompressobj(31), bytearray(), 0
    file_digest = sha256()
    need = None
    for block in iter(lambda: src.read(CHUNK), b""):
        file_digest.update(block)
        while block:
            require(not z.eof, "trailing data after gzip")
            payload = z.decompress(block, CHUNK)
            require(not z.unused_data, "trailing gzip member or data")
            block = z.unconsumed_tail
            data.extend(payload)
            total += len(payload)
            while len(data) >= 12:
                if need is None:
                    length, crc = struct.unpack_from("<QI", data)
                    require(masked(data[:8]) == crc, "length CRC32C")
                    require(0 < length <= MAX_FRAME, "TFRecord size")
                    need = length+16
                if len(data) < need:
                    break
                item = bytes(memoryview(data)[12:need-4])
                require(masked(item) == struct.unpack_from("<I", data, need-4)[0], "data CRC32C")
                del data[:need]
                need = None
                yield item
    require(z.eof or allow_prefix, "incomplete gzip")
    require(not data or (allow_prefix and not z.eof), "incomplete TFRecord")
    stats.update(source_sha256=file_digest.hexdigest(), decompressed_bytes=total,
                 gzip_complete=z.eof, incomplete_frame_bytes=len(data),
                 incomplete_frame_expected_bytes=need)


def varint(buf, pos):
    n = 0
    for shift in range(0, 70, 7):
        require(pos < len(buf), "truncated varint")
        b = buf[pos]
        require(shift != 63 or b < 2, "varint overflow")
        pos += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, pos
    raise ValueError("bad varint")


def fields(buf):
    """Decode only standard non-group protobuf wire types. Blobs stay as views."""
    pos = 0
    while pos < len(buf):
        tag, pos = varint(buf, pos)
        num, kind = tag >> 3, tag & 7
        require(0 < num < 1 << 29, "protobuf tag")
        if kind == 0:
            value, pos = varint(buf, pos)
        else:
            if kind == 2:
                n, pos = varint(buf, pos)
            else:
                require(kind in (1,5), "protobuf type")
                n = 8 if kind == 1 else 4
            require(pos+n <= len(buf), "protobuf size")
            value = buf[pos:pos+n]
            pos += n
        yield num, kind, value


def packed(kind, value):
    if kind == 0:
        yield value
        return
    require(kind == 2, "integer list")
    p = 0
    while p < len(value):
        n, p = varint(value, p)
        yield n


def message(buf):
    return {i: v for i, t, v in fields(buf) if t == 2}


def feature_lists(raw):
    wanted = {"step_instructions", "screenshots", "accessibility_trees", "actions",
              "screenshot_widths", "screenshot_heights"}
    features = message(memoryview(raw))[1]
    result = {}
    for tag, kind, item in fields(features):
        if tag != 1:
            continue
        require(kind == 2, "feature map")
        entry = message(item)
        name = bytes(entry[1]).decode("utf-8")
        if name not in wanted:
            continue
        require(name not in result, "duplicate feature")
        integer = name in ("screenshot_widths", "screenshot_heights")
        values = message(entry[2])[3 if integer else 1]
        items = []
        for i, t, value in fields(values):
            if i == 1:
                if integer:
                    items.extend(packed(t, value))
                else:
                    require(t == 2, "bytes list")
                    items.append(value)
        result[name] = items
    require(set(result) == wanted, "missing AndroidControl feature")
    return result


def signed32(n):
    return ((n + (1 << 31)) & 0xffffffff) - (1 << 31)


def visible_nodes(forest, width, height):
    """Use per-window IDs only to reconstruct local, visible direct edges."""
    nodes = []
    for number, kind, window in fields(forest):
        if (number, kind) != (1, 2):
            continue
        tree = message(window).get(11, b"")
        by_id, edges = {}, []
        for num, typ, item in fields(tree):
            if (num, typ) != (1, 2):
                continue
            values, children = {}, []
            for k, t, v in fields(item):
                if k == 25:
                    children.extend(packed(t, v))
                elif k in (2,3,4,5,7) and t == 2:
                    values[k] = v
                elif t == 0:
                    values[k] = v
            if not values.get(23):
                continue
            box = {i: signed32(n) for i,t,n in fields(values.get(2, b"")) if t == 0}
            x1, y1 = max(0, box.get(1,0)), max(0, box.get(2,0))
            x2, y2 = min(width, box.get(3,0)), min(height, box.get(4,0))
            if x2 <= x1 or y2 <= y1:
                continue

            def label(key):
                if key != 3 and values.get(20):
                    return ""
                return bytes(values.get(key, b"")).decode("utf-8")

            local = values.get(1, 0)
            require(local not in by_id, "duplicate visible node ID")
            here = by_id[local] = len(nodes)
            edges.append((here, children))
            node = dict(bounds=[x1,y1,x2,y2], text=label(7), description=label(4),
                        hint=label(5), class_name=label(3))
            for key, n in (("clickable",14), ("long_clickable",19), ("editable",15), ("enabled",16),
                           ("scrollable",21), ("checked",13), ("selected",22), ("focused",18)):
                node[key] = bool(values.get(n, 0))
            nodes.append(node)
        for here, children in edges:
            nodes[here]["children"] = [by_id[i] for i in children if i in by_id and by_id[i] != here]
    return nodes


def episode(raw):
    f = feature_lists(raw)
    n = len(f["step_instructions"])
    require(n == len(f["actions"]) and n > 0, "step alignment")
    require(all(len(f[k]) == n+1 for k in ("accessibility_trees","screenshots",
                "screenshot_widths","screenshot_heights")), "observation alignment")
    frames = []
    for i, instruction in enumerate(f["step_instructions"]):
        w, h = f["screenshot_widths"][i], f["screenshot_heights"][i]
        png = f["screenshots"][i]
        require(len(png) >= 24 and bytes(png[:8]) == b"\x89PNG\r\n\x1a\n" and
                bytes(png[12:16]) == b"IHDR" and struct.unpack_from(">II", png,16) == (w,h)
                and w > 0 and h > 0, "PNG dimension mismatch")
        nodes = visible_nodes(f["accessibility_trees"][i], w, h)
        frames.append(dict(instruction=bytes(instruction).decode("utf-8"), width=w, height=h, nodes=nodes))
    # The action bytes remain opaque until the isolated scoring side requests them.
    return frames, [bytes(item) for item in f["actions"]]


def signature(path):
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


@lru_cache(maxsize=4)
def _scan(path, sig, allow_prefix):
    observations, labels, lengths, stats = [], [], [], {}
    with path.open("rb") as f:
        for raw in records(f, allow_prefix, stats):
            frames, hidden = episode(raw)
            lengths.append(len(frames))
            observations.extend(json.dumps(row, ensure_ascii=False, separators=(",",":")) for row in frames)
            labels.extend(hidden)
    require(signature(path) == sig and lengths, "source changed or no complete episodes")
    stats.update(episodes=len(lengths), steps=len(labels))
    return observations, labels, lengths, stats


def _data(path, allow_prefix):
    path = Path(path).resolve()
    return _scan(path, signature(path), allow_prefix)


def observations(path, *, allow_prefix=False):
    for row in _data(path, allow_prefix)[0]:
        yield json.loads(row)


def task_lengths(path, *, allow_prefix=False):
    """Score-side only."""
    yield from _data(path, allow_prefix)[2]


def references(path, predictions, seal, *, allow_prefix=False):
    """Score-side only. Check the independently frozen SHA-256 and JSON row count."""
    raw = Path(predictions).read_bytes()
    require(sha256(raw).hexdigest() == seal, "unsealed prediction bytes")
    decisions = json.loads(raw)
    labels = _data(path, allow_prefix)[1]
    require(type(decisions) is list and len(decisions) == len(labels), "prediction count")
    for hidden in labels:
        yield json.loads(hidden)


def collect(path, *, allow_prefix=False):
    observed = list(observations(path, allow_prefix=allow_prefix))
    stats = _data(path, allow_prefix)[3].copy()
    stats.update(visible_nodes=sum(len(x["nodes"]) for x in observed),
                 empty_trees=sum(not x["nodes"] for x in observed),
                 dimensions=dict(Counter(f'{x["width"]}x{x["height"]}' for x in observed)))
    return stats


def export_observations(path, target, *, allow_prefix=False):
    """Create an observation-only JSON array once without overwriting any file."""
    prepared = _data(path, allow_prefix)[0]
    fd = os.open(target, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("[")
        for i, entry in enumerate(prepared):
            if i:
                f.write(",")
            f.write(entry)
        f.write("]\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--allow-prefix", action="store_true", help="allow a missing final gzip trailer or frame")
    parser.add_argument("--out", type=Path, help="private, newly created observation-only array")
    args = parser.parse_args()
    if args.out:
        export_observations(args.path, args.out, allow_prefix=args.allow_prefix)
    print(json.dumps(collect(args.path, allow_prefix=args.allow_prefix), sort_keys=True, indent=2))
