"""Read retained typed snapshots without importing classes or unpickling objects."""
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
import numpy as np
from n4_return_pack import MAX_RECORDS, admit_name, read_record, scan_pack

KEY = re.compile(r"(npy|node|graph|bytes):[0-9a-f]{64}\Z")

def parse_json(raw):
    def reject(value):
        raise ValueError("Nonstandard JSON number: " + value)
    return json.loads(raw, parse_constant=reject)

def regular_bytes(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Unsafe or overlarge retained metadata")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Retained metadata grew beyond its bound")
    return raw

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

def _index(root, name):
    root = Path(root).resolve(strict=True)
    admit_name(name)
    capture_dir = root / name
    if capture_dir.is_symlink() or capture_dir.resolve(strict=True).parent != root:
        raise ValueError("Requested capture escaped root")
    wanted = capture_dir / "RETURN.json"
    target_raw = regular_bytes(wanted, 65536)
    target = parse_json(target_raw)
    sequence = target["capture_sequence"]
    if type(sequence) is not int or sequence < 1:
        raise ValueError("Invalid requested capture sequence")
    records, captures = {}, []
    for metadata_count, path in enumerate(root.glob("*/RETURN.json"), 1):
        if metadata_count > 32768:
            raise ValueError("Capture metadata-count bound exceeded")
        if path.parent.is_symlink() or path.parent.resolve().parent != root:
            raise ValueError("Capture directory escaped root")
        raw = regular_bytes(path, 65536)
        row = parse_json(raw)
        number = row["capture_sequence"]
        if type(number) is not int or number < 1:
            raise ValueError("Invalid capture sequence")
        if number <= sequence:
            captures.append((number, path, raw, row))
    if len(captures) > 32768:
        raise ValueError("Capture-count bound exceeded")
    total_bytes, total_records = 0, 0
    for _, _, _, row in captures:
        size, count = row["pack"]["bytes"], row["pack"]["records"]
        if type(size) is not int or size < 0 or type(count) is not int or count < 0:
            raise ValueError("Invalid declared pack extent")
        total_bytes += size
        total_records += count
    if total_bytes > (3 << 30) + (64 << 20) or total_records > 2000000:
        raise ValueError("Total retained pack/index bound exceeded before scan")
    captures.sort(key=lambda row: row[0])
    previous, numbers = None, set()
    for number, path, raw, row in captures:
        if number in numbers or row["schema"] != "hepta.natural400.return.v1":
            raise ValueError("Duplicate capture or wrong schema")
        numbers.add(number)
        if (row["name"] != path.parent.name or row["pack"]["path"] != "PAYLOAD.pack"
                or row["previous_return_sha256"] != previous
                or row["new_content_records"] != row["pack"]["records"]):
            raise ValueError("Capture name/chain/count differs")
        intent_raw = regular_bytes(path.parent / "RETURNED.json", 65536)
        intent = parse_json(intent_raw)
        if (hashlib.sha256(intent_raw).hexdigest() != row["returned_intent_sha256"]
                or intent["capture_sequence"] != number or intent["name"] != row["name"]):
            raise ValueError("Returned-call intent identity differs")
        parsed = scan_pack(path.parent / "PAYLOAD.pack", row["pack"])
        if set(parsed) & set(records):
            raise ValueError("Committed immutable content was duplicated")
        records.update(parsed)
        previous = hashlib.sha256(raw).hexdigest()
    if not captures or captures[-1][1] != wanted:
        raise ValueError("Requested complete capture is absent")

    return target, records, {row["name"]: row for _, _, _, row in captures}

def _expand_capture(target, records):
    def content(key, kind):
        if type(key) is not str or KEY.fullmatch(key) is None or not key.startswith(kind + ":"):
            raise ValueError("Wrong typed content reference")
        if key not in records:
            raise ValueError("Missing earlier committed content")
        return read_record(records[key], key)

    graph = parse_json(content(target["graph"], "graph"))
    if set(graph) != {"root", "nodes"} or type(graph["nodes"]) is not list or len(graph["nodes"]) > MAX_RECORDS:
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
                raise ValueError("Immutable byte payload length differs")
            byte_values[value["python_bytes"]] = raw
            return value
        if set(value) != {"object_ref"}:
            valid = ({"python_float_hex", "ieee754_le_hex"}, {"numpy_scalar_dtype", "raw_hex"},
                     {"module", "source_file", "sha256"})
            if set(value) not in valid:
                raise ValueError("Unknown scalar encoding")
            return value
        token = value["object_ref"]
        if type(token) is not int or not 0 <= token < len(graph["nodes"]):
            raise ValueError("Object reference outside graph")
        if token in seen:
            return {"object_ref": token}
        seen.add(token)
        node = parse_json(content(graph["nodes"][token], "node"))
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
                result = [[expand(k, depth + 1), expand(v, depth + 1)] for k, v in node["items"]]
                return {"object_id": token, "dict_items": result}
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
    return {"manifest": target, "value": value, "array_bytes": arrays, "byte_values": byte_values}

def read_capture(root, name):
    """Read one complete capture through its original committed prefix."""
    target, records, _ = _index(root, name)
    return _expand_capture(target, records)

def read_captures(root, names):
    """One validated prefix scan, then complete per-capture expansion.

    No retained classes are imported and no model/codec operation is run.
    Each NPY/bytes record is reread and content-checked when consumed.
    """
    if type(names) not in (tuple, list) or not 1 <= len(names) <= 32768:
        raise ValueError("Bounded explicit capture-name sequence")
    if len(set(names)) != len(names):
        raise ValueError("Duplicate requested capture")
    root = Path(root).resolve(strict=True)
    wanted = []
    for name in names:
        admit_name(name)
        directory = root / name
        if directory.is_symlink() or directory.resolve(strict=True).parent != root:
            raise ValueError("Requested capture escaped root")
        row = parse_json(regular_bytes(directory / "RETURN.json", 65536))
        if type(row.get("capture_sequence")) is not int or row["capture_sequence"] < 1:
            raise ValueError("Invalid requested capture sequence")
        wanted.append((row["capture_sequence"], name))
    _, records, retained = _index(root, max(wanted)[1])
    for _, name in wanted:
        if name not in retained:
            raise ValueError("Requested complete capture missing from validated prefix")
        yield name, _expand_capture(retained[name], records)
