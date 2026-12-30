"""Bounded standard-library I/O and exact dyadic arithmetic; no model execution."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys

Q = 149
MEMORY_LIMIT = 536870912


def need(condition, code):
    if not condition:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parsed(raw):
    def unique(items):
        value = {}
        for key, item in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    def finite(value):
        result = float(value)
        need(math.isfinite(result), "NONFINITE_JSON_NUMBER")
        return result
    def constant(_value):
        raise ValueError("NONFINITE_JSON_CONSTANT")
    return json.loads(raw, object_pairs_hook=unique, parse_float=finite,
                      parse_constant=constant)


def signature(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def read_bound(path, expected, cap):
    path = Path(path)
    need(not path.is_symlink(), "INPUT_SYMLINK")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "INPUT_SIZE_OR_TYPE")
        raw = stream.read(cap+1)
        need(signature(before) == signature(os.fstat(stream.fileno())), "INPUT_CHANGED_DURING_READ")
    need(len(raw) == before.st_size and sha(raw) == expected, "INPUT_SHA_OR_LENGTH")
    return raw


def file_sha(stream):
    stream.seek(0)
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1048576), b""):
        digest.update(block)
    return digest.hexdigest()


def tensor_table(stream, size):
    stream.seek(0)
    prefix = stream.read(8)
    need(len(prefix) == 8, "SAFETENSORS_PREFIX")
    count = struct.unpack("<Q", prefix)[0]
    need(2 <= count <= 65536 and count+8 <= size, "SAFETENSORS_HEADER_SIZE")
    raw = stream.read(count)
    need(len(raw) == count, "SAFETENSORS_HEADER_SHORT")
    table = parsed(raw)
    need(isinstance(table, dict) and len(table) <= 1024, "SAFETENSORS_TABLE")
    widths = {"F16": 2, "F32": 4, "F64": 8, "BF16": 2, "I8": 1, "U8": 1,
              "I16": 2, "U16": 2, "I32": 4, "U32": 4, "I64": 8, "U64": 8, "BOOL": 1}
    spans = []
    for name, item in table.items():
        if name == "__metadata__":
            continue
        need(isinstance(name, str) and set(item) == {"dtype", "shape", "data_offsets"}, "TENSOR_FIELDS")
        shape, offsets = item["shape"], item["data_offsets"]
        need(isinstance(shape, list) and len(shape) <= 8
             and all(type(v) is int and v >= 0 for v in shape), "TENSOR_SHAPE")
        need(item["dtype"] in widths and isinstance(offsets, list) and len(offsets) == 2
             and all(type(v) is int for v in offsets), "TENSOR_DTYPE_OR_OFFSETS")
        left, right = offsets
        need(0 <= left <= right <= size-count-8, "TENSOR_BOUNDS")
        need(right-left == math.prod(shape)*widths[item["dtype"]], "TENSOR_BYTE_COUNT")
        spans.append((left, right))
    cursor = 0
    for left, right in sorted(spans):
        need(left == cursor, "TENSOR_GAP_OR_OVERLAP")
        cursor = right
    need(cursor == size-count-8, "SAFETENSORS_TRAILING_BYTES")
    return table, count+8, raw


def tensor_bytes(stream, start, item):
    left, right = item["data_offsets"]
    need(right-left <= 524288, "SELECTED_TENSOR_CAP")
    stream.seek(start+left)
    raw = stream.read(right-left)
    need(len(raw) == right-left, "SELECTED_TENSOR_SHORT")
    return raw


def decode_exact(raw, dtype):
    need(dtype in ("F16", "F32"), "EXACT_DTYPE")
    result = []
    width, fraction_bits, exponent_bits = (2, 10, 5) if dtype == "F16" else (4, 23, 8)
    need(len(raw) % width == 0, "EXACT_WORD_ALIGNMENT")
    for (word,) in struct.iter_unpack("<H" if width == 2 else "<I", raw):
        exponent = (word >> fraction_bits) & ((1 << exponent_bits)-1)
        fraction = word & ((1 << fraction_bits)-1)
        need(exponent != (1 << exponent_bits)-1, "NONFINITE_WEIGHT_OR_INPUT")
        if dtype == "F16":
            integer = fraction << 125 if exponent == 0 else ((1 << 10)+fraction) << (exponent+124)
        else:
            integer = fraction if exponent == 0 else ((1 << 23)+fraction) << (exponent-1)
        result.append(-integer if word >> (width*8-1) else integer)
    return result


def tensor_hash(raw, shape):
    digest = hashlib.sha256(canonical({"shape": shape, "dtype": "torch.float32"}))
    digest.update(raw)
    return digest.hexdigest()


def npy_f32(raw, expected_shape):
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "NPY_MAGIC_OR_VERSION")
    width = 2 if raw[6] == 1 else 4
    count = int.from_bytes(raw[8:8+width], "little")
    need(1 <= count <= 4096, "NPY_HEADER_SIZE")
    start = 8+width+count
    header = ast.literal_eval(raw[8+width:start].decode("latin1"))
    need(set(header) == {"descr", "fortran_order", "shape"}
         and header["descr"] == "<f4" and header["fortran_order"] is False
         and header["shape"] == tuple(expected_shape), "NPY_SCHEMA")
    data = raw[start:]
    need(len(data) == 4*math.prod(expected_shape), "NPY_PAYLOAD_SIZE")
    return data


def zip_inventory(archive, count, total_cap, member_cap):
    infos = archive.infolist()
    names = [item.filename for item in infos]
    need(len(infos) == count and len(set(names)) == count, "ZIP_MEMBER_COUNT")
    need(sum(item.file_size for item in infos) <= total_cap, "ZIP_EXPANDED_SIZE")
    for item in infos:
        need(not item.is_dir() and not item.filename.startswith("/")
             and ".." not in Path(item.filename).parts and not item.flag_bits & 1
             and 0 <= item.file_size <= member_cap, "ZIP_MEMBER_DOMAIN")
    return names


def write_json(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value)+b"\n")


def resources():
    group = next(line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::"))
    root = Path("/sys/fs/cgroup")/group.lstrip("/")
    value = {name: (root/name).read_text().strip()
             for name in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
    quota, period = value["cpu.max"].split()
    events = dict(line.split() for line in value["memory.events"].splitlines())
    need(value["memory.max"] != "max" and 0 < int(value["memory.max"]) <= MEMORY_LIMIT,
         "MEMORY_LIMIT_CONTRACT")
    need(int(value["memory.peak"]) <= int(value["memory.max"]), "MEMORY_PEAK_CONTRACT")
    need(quota != "max" and 0 < int(quota) <= int(period), "CPU_QUOTA_CONTRACT")
    need(all(int(events.get(key, 0)) == 0 for key in ("oom", "oom_kill", "oom_group_kill")), "OOM_CONTRACT")
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 15, "NICE_CONTRACT")
    value["cpu_affinity_count"] = len(os.sched_getaffinity(0))
    need(value["cpu_affinity_count"] == 1, "CPU_AFFINITY_CONTRACT")
    return value


def isolated_process():
    os.umask(0o077)
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    def audit(event, _args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise PermissionError("NO_NETWORK_IN_ACT_BOUND_STAGE")
    sys.addaudithook(audit)
    need(not any(name.split(".")[0] in {"torch", "numpy", "tensorflow"} for name in sys.modules),
         "NO_ML_IMPORTS")
    return resources()
