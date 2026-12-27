"""Bounded aggregate snapshot reader; no class import, pickle or model replay."""
import ast
import hashlib
import os
import stat
from pathlib import Path
import re
import struct
import numpy as np
import n4_fraction
from n4_return_pack import (
    FILE, HEX, MAX_CAPTURES, MAX_RECORDS, MAX_META, RecordReader, admit_name,
    admit_group_checkpoint, parse_json, scan_log)

KEY = re.compile(r"(npy|node|graph|bytes):[0-9a-f]{64}\Z")

def check_npy(raw, row):
    if (type(row.get("bytes")) is not int or row["bytes"] < 0
            or type(row.get("dtype")) is not str or type(row.get("shape")) is not list
            or any(type(n) is not int or n < 0 for n in row["shape"])):
        raise ValueError("Invalid declared NPY type/shape/length")
    if len(raw) < 10 or raw[:6] != b"\x93NUMPY":
        raise ValueError("Array record is not NPY")
    version = tuple(raw[6:8])
    if version == (1, 0):
        width, header_length = 2, struct.unpack_from("<H", raw, 8)[0]
    elif version in ((2, 0), (3, 0)) and len(raw) >= 12:
        width, header_length = 4, struct.unpack_from("<I", raw, 8)[0]
    else:
        raise ValueError("Unsupported bounded NPY version")
    start, stop = 8 + width, 8 + width + header_length
    if not 0 < header_length <= 65536 or stop > len(raw):
        raise ValueError("Invalid NPY header length")
    header = ast.literal_eval(raw[start:stop].decode("utf-8" if version == (3, 0) else "latin1"))
    if (type(header) is not dict or set(header) != {"descr", "fortran_order", "shape"}
            or type(header["fortran_order"]) is not bool or type(header["shape"]) is not tuple
            or len(header["shape"]) > 64
            or any(type(n) is not int or n < 0 for n in header["shape"])):
        raise ValueError("Invalid NPY header fields")
    dtype = np.dtype(header["descr"])
    count = 1
    for size in header["shape"]:
        count *= size
    if (dtype.hasobject or list(header["shape"]) != row["shape"]
            or dtype.str != row["dtype"] or count * dtype.itemsize != len(raw) - stop
            or len(raw) != row["bytes"]):
        raise ValueError("NPY shape/type/body differs from retained declaration")


def _index(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("A retained regular store directory is required")
    root = root.resolve(strict=True)
    if (root / "STORAGE_FAILURE.json").exists():
        raise ValueError("Storage failure marker forbids a successful readback claim")
    # Framing alone is insufficient. The actual writer checkpoint must cover
    # this exact whole file. A complete but unACKed tail is never promoted here.
    path = root / "GROUP_CLOSE.json"
    if not path.exists():
        path = root / "READBACK_CHECKPOINT.json"
    if path.is_symlink():
        raise ValueError("Regular original group checkpoint required")
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 < before.st_size <= MAX_META:
            raise ValueError("Bounded original group checkpoint required")
        raw = handle.read(MAX_META + 1)
        after = os.fstat(handle.fileno())
    token = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if token(before) != token(after) or len(raw) != before.st_size:
        raise ValueError("Group checkpoint changed during readback")
    marker = parse_json(raw)
    groups = admit_group_checkpoint(marker)
    index = scan_log(root / FILE, acknowledged_groups=groups)
    frontier = marker["frontier"]
    if (index["bytes"] != marker["file"]["bytes"]
            or index["sha256"] != marker["file"]["sha256"]
            or index["frame_count"] != frontier["durable_frames"]
            or index["last_frame_sha256"] != frontier["last_durable_frame_sha256"]
            or len(index["captures"]) != marker["captures_durable"]
            or len(index["events"]) != marker["events_durable"]):
        raise ValueError("Acknowledged checkpoint and complete data snapshot differ")
    index["durability_checkpoint"] = {"name": path.name, "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(), "schema": marker["schema"]}
    return index


def _scalar(value):
    if set(value) == n4_fraction.FIELDS:
        n4_fraction.decode(value)
        return value
    if set(value) == {"python_float_hex", "ieee754_le_hex"}:
        raw = value["ieee754_le_hex"]
        if type(raw) is not str or len(raw) != 16 or re.fullmatch("[0-9a-f]{16}", raw) is None:
            raise ValueError("Wrong F64 scalar words")
        if struct.unpack("<d", bytes.fromhex(raw))[0].hex() != value["python_float_hex"]:
            raise ValueError("F64 scalar display and original words differ")
        return value
    if set(value) == {"numpy_scalar_dtype", "raw_hex"}:
        if type(value["numpy_scalar_dtype"]) is not str or type(value["raw_hex"]) is not str:
            raise ValueError("Wrong NumPy scalar metadata")
        dtype = np.dtype(value["numpy_scalar_dtype"])
        raw = value["raw_hex"]
        if (dtype.hasobject or dtype.fields is not None or len(raw) != 2 * dtype.itemsize
                or re.fullmatch("[0-9a-f]*", raw) is None):
            raise ValueError("Unsafe scalar dtype or length")
        return value
    if set(value) == {"module", "source_file", "sha256"}:
        if type(value["module"]) is not str:
            raise ValueError("Wrong retained module name")
        filename, digest = value["source_file"], value["sha256"]
        if not ((filename is None and digest is None) or
                (type(filename) is str and type(digest) is str and HEX.fullmatch(digest))):
            raise ValueError("Retained module source identity differs")
        return value
    raise ValueError("Unknown scalar encoding")


def _expand_capture(target, index, reader):
    records = index["records"]
    def content(key, kind):
        if (type(key) is not str or KEY.fullmatch(key) is None
                or not key.startswith(kind + ":") or key not in records
                or records[key]["frame_sequence"] > target["frame_sequence"]):
            raise ValueError("Wrong or missing typed content reference")
        return reader.content(records[key], key)

    graph = parse_json(content(target["graph"], "graph"))
    if (type(graph) is not dict or set(graph) != {"root", "nodes"}
            or type(graph["nodes"]) is not list or len(graph["nodes"]) > MAX_RECORDS):
        raise ValueError("Malformed or overlarge object graph")
    seen, arrays, byte_values = set(), {}, {}
    def expand(value, depth=0):
        if depth > 256:
            raise ValueError("Typed graph recursion bound")
        if value is None or type(value) in (str, bool, int):
            return value
        if type(value) is not dict:
            raise ValueError("Malformed typed value")
        if set(value) == {"python_bytes", "length"}:
            length = value["length"]
            if type(length) is not int or length < 0:
                raise ValueError("Invalid immutable byte length")
            raw = content(value["python_bytes"], "bytes")
            if len(raw) != length:
                raise ValueError("Immutable bytes length differs")
            byte_values[value["python_bytes"]] = raw
            return value
        if set(value) != {"object_ref"}:
            return _scalar(value)
        token = value["object_ref"]
        if type(token) is not int or not 0 <= token < len(graph["nodes"]):
            raise ValueError("Object reference outside graph")
        if token in seen:
            return {"object_ref": token}
        seen.add(token)
        node = parse_json(content(graph["nodes"][token], "node"))
        if type(node) is not dict:
            raise ValueError("Object node must be a mapping")
        kind = node.get("kind")
        if kind == "array":
            if set(node) != {"kind", "content", "bytes", "dtype", "shape"}:
                raise ValueError("Wrong array node")
            raw = content(node["content"], "npy")
            check_npy(raw, node)
            arrays[node["content"]] = raw
            return {"object_id": token, "array": {k: v for k, v in node.items() if k != "kind"}}
        if kind in ("tuple", "list", "dict"):
            if set(node) != {"kind", "items"} or type(node["items"]) is not list:
                raise ValueError("Wrong container node")
            if kind == "dict":
                if any(type(pair) is not list or len(pair) != 2 for pair in node["items"]):
                    raise ValueError("Malformed dictionary pair")
                return {"object_id": token, "dict_items":
                    [[expand(k, depth + 1), expand(v, depth + 1)] for k, v in node["items"]]}
            return {"object_id": token, kind: [expand(v, depth + 1) for v in node["items"]]}
        if kind == "class":
            if (set(node) != {"kind", "class", "fields"} or type(node["class"]) is not str
                    or type(node["fields"]) is not list
                    or any(type(pair) is not list or len(pair) != 2 or type(pair[0]) is not str
                           for pair in node["fields"])):
                raise ValueError("Malformed class snapshot")
            return {"object_id": token, "class": node["class"],
                    "fields": [[key, expand(value, depth + 1)] for key, value in node["fields"]]}
        raise ValueError("Unknown typed node kind")
    value = expand(graph["root"])
    if len(seen) != len(graph["nodes"]):
        raise ValueError("Unreachable object nodes in snapshot")
    begin = parse_json(reader.raw(target["begin_locator"], target["begin_locator"]["sha256"]))
    manifest = {**target, "computation_returned": begin["computation_returned"],
        "durability_checkpoint": index["durability_checkpoint"],
        "not_a_producer_success_claim": True,
        "consumer_requires_matching_actual_successful_process_and_archive": True}
    return {"manifest": manifest, "value": value, "array_bytes": arrays, "byte_values": byte_values}


def read_captures(root, names):
    """One whole-file snapshot scan; exact referenced words are reread per expansion."""
    if type(names) not in (tuple, list) or not 1 <= len(names) <= MAX_CAPTURES:
        raise ValueError("Bounded explicit capture names required")
    for name in names:
        admit_name(name)
    if len(set(names)) != len(names):
        raise ValueError("Duplicate requested capture")
    index = _index(root)
    if any(name not in index["captures"] for name in names):
        raise ValueError("Requested complete capture is absent")
    reader = RecordReader(index["path"])
    try:
        for name in names:
            yield name, _expand_capture(index["captures"][name], index, reader)
    finally:
        reader.close()


def read_capture(root, name):
    iterator = read_captures(root, (name,))
    try:
        return next(iterator)[1]
    finally:
        iterator.close()


def read_events(root):
    """Whole-snapshot integrity first; later legitimate appends are outside this snapshot."""
    index = _index(root)
    reader = RecordReader(index["path"])
    try:
        for locator in index["events"]:
            yield parse_json(reader.raw(locator, locator["sha256"]))
    finally:
        reader.close()
