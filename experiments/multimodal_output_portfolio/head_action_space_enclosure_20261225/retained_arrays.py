"""Read bounded retained NPY/NPZ words without importing NumPy or any model."""
import ast
from dataclasses import dataclass
import hashlib
import io
import json
import math
import struct
import zipfile


@dataclass(frozen=True)
class Array:
    dtype: str
    shape: tuple
    raw: bytes
    values: tuple

    def at(self, *indices):
        if len(indices) != len(self.shape):
            raise ValueError("Wrong retained coordinate rank")
        offset = 0
        for index, size in zip(indices, self.shape):
            if type(index) is not int or not 0 <= index < size:
                raise ValueError("Wrong retained coordinate")
            offset = offset*size + index
        return self.values[offset]


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def npy(raw):
    if raw[:6] != b"\x93NUMPY":
        raise ValueError("Expected retained NPY")
    version = tuple(raw[6:8])
    if version == (1, 0):
        size, start = struct.unpack("<H", raw[8:10])[0], 10
    elif version in ((2, 0), (3, 0)):
        size, start = struct.unpack("<I", raw[8:12])[0], 12
    else:
        raise ValueError("Unsupported NPY version")
    if size > 65536:
        raise ValueError("NPY header cap")
    header = ast.literal_eval(raw[start:start+size].decode("utf-8" if version == (3, 0) else "latin1"))
    if set(header) != {"descr", "fortran_order", "shape"} or header["fortran_order"]:
        raise ValueError("Only the saved C-order numeric arrays are admitted")
    shape, dtype, body = header["shape"], header["descr"], raw[start+size:]
    if type(shape) is not tuple or len(shape) > 4:
        raise ValueError("Array shape")
    count = 1
    for extent in shape:
        if type(extent) is not int or not 0 <= extent <= 65536:
            raise ValueError("Array extent")
        count *= extent
    formats = {"<f8": ("d", 8), "<i8": ("q", 8), "<u8": ("Q", 8), "|u1": ("B", 1), "|b1": ("?", 1)}
    if dtype not in formats or count > 262144:
        raise ValueError("Saved dtype or word cap")
    code, width = formats[dtype]
    if len(body) != count*width:
        raise ValueError("Array payload length")
    values = tuple(x[0] for x in struct.iter_unpack("<"+code, body))
    if dtype == "<f8" and not all(math.isfinite(x) for x in values):
        raise ValueError("Nonfinite retained word")
    return Array(dtype, shape, body, values)


def npz(raw):
    if len(raw) > 4 << 20:
        raise ValueError("Original NPZ cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or not 1 <= len(names) <= 65:
            raise ValueError("NPZ membership")
        if sum(x.file_size for x in z.infolist()) > 4 << 20 or z.testzip() is not None:
            raise ValueError("NPZ expansion/CRC")
        if any("/" in x or not x.endswith(".npy") for x in names):
            raise ValueError("NPZ member path")
        return {name[:-4]: npy(z.read(name)) for name in names}


def typed(arrays):
    layout = arrays["typed_tree_json"]
    if layout.dtype != "|u1" or len(layout.shape) != 1:
        raise ValueError("Typed tree byte layout")
    tree = json.loads(layout.raw)
    def visit(node, depth=0):
        if depth > 12:
            raise ValueError("Typed tree depth")
        if type(node) is dict:
            if "array" in node:
                if set(node) != {"array", "dtype", "shape"}:
                    raise ValueError("Array reference")
                a = arrays[node["array"]]
                if a.dtype != node["dtype"] or list(a.shape) != node["shape"]:
                    raise ValueError("Array reference identity")
                return a
            if set(node) == {"binary64_le"}:
                raw = bytes.fromhex(node["binary64_le"])
                if len(raw) != 8:
                    raise ValueError("Scalar width")
                value = struct.unpack("<d", raw)[0]
                if not math.isfinite(value):
                    raise ValueError("Scalar finite")
                return value
            if set(node) == {"dataclass", "fields"}:
                return {"__type__": node["dataclass"], **{k: visit(v, depth+1) for k, v in node["fields"].items()}}
            for tag, constructor in (("tuple", tuple), ("list", list)):
                if set(node) == {tag}:
                    return constructor(visit(v, depth+1) for v in node[tag])
            if set(node) == {"dict"}:
                return {k: visit(v, depth+1) for k, v in node["dict"].items()}
            raise ValueError("Unknown typed node")
        if node is None or type(node) in (str, int, bool):
            return node
        raise ValueError("Unexpected typed primitive")
    return visit(tree)


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.raw == b.raw


def digest(domain, arrays):
    h = hashlib.sha256(domain.encode())
    for name, a in arrays:
        h.update((name+repr((a.dtype, a.shape))).encode())
        h.update(a.raw)
    return h.hexdigest()


def layout(a, shape, dtype="<f8"):
    if not isinstance(a, Array) or a.dtype != dtype or a.shape != tuple(shape):
        raise ValueError("Retained typed layout differs")
    return a


def plain(value):
    if isinstance(value, Array):
        return {"dtype": value.dtype, "shape": list(value.shape), "raw_hex": value.raw.hex()}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value
