"""Independent bounded ZIP/NPY primitives. Standard library only; no unpickling."""
import ast
from dataclasses import dataclass
from functools import cached_property
import hashlib
import io
import json
import math
from pathlib import PurePosixPath
import re
import struct
import zipfile

EPS = 2.0**-52
FORMATS = {"f4": "f", "f8": "d", "i1": "b", "u1": "B", "i2": "h", "u2": "H",
           "i4": "i", "u4": "I", "i8": "q", "u8": "Q", "b1": "?"}
PROFILES = {"float64": (2e-10, 2e-10), "float32": (2e-8, 9.5367431640625e-7)}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def json_bytes(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def format_for(dtype):
    require(isinstance(dtype, str) and re.fullmatch(r"[<>|][fiub][1248]", dtype),
            "Primitive explicit-endian dtype required")
    kind = dtype[1:]
    require(kind in FORMATS, "Unsupported primitive dtype")
    require(dtype[0] != "|" or kind.endswith("1"), "Multibyte dtype requires explicit byte order")
    return ("<" if dtype[0] == "|" else dtype[0])+FORMATS[kind]


@dataclass(frozen=True)
class Array:
    dtype: str
    shape: tuple
    raw: bytes

    def __post_init__(self):
        fmt = format_for(self.dtype)
        require(all(type(n) is int and 0 <= n <= 10000000 for n in self.shape), "Invalid array dimension")
        require(len(self.raw) == math.prod(self.shape)*struct.calcsize(fmt), "Array byte count differs")

    @cached_property
    def values(self):
        return tuple(item[0] for item in struct.iter_unpack(format_for(self.dtype), self.raw))

    @property
    def metadata(self):
        return dict(dtype=self.dtype, shape=list(self.shape), bytes=len(self.raw), sha256=sha(self.raw))

    @property
    def finite(self):
        return all(math.isfinite(value) for value in self.values)

    def prefix(self, count):
        require(self.shape and 0 <= count <= self.shape[0], "Invalid row prefix")
        width = math.prod(self.shape[1:])*struct.calcsize(format_for(self.dtype))
        return Array(self.dtype, (count, *self.shape[1:]), self.raw[:count*width])

    def rows(self, indices):
        require(self.shape and all(0 <= i < self.shape[0] for i in indices), "Invalid row subset")
        width = math.prod(self.shape[1:])*struct.calcsize(format_for(self.dtype))
        return Array(self.dtype, (len(indices), *self.shape[1:]),
                     b"".join(self.raw[i*width:(i+1)*width] for i in indices))

    def cast(self, dtype):
        return array(dtype, self.shape, self.values)


def array(dtype, shape, values):
    fmt = format_for(dtype)
    return Array(dtype, tuple(shape), b"".join(struct.pack(fmt, value) for value in values))


def exact(left, right, label):
    require(left.dtype == right.dtype and left.shape == right.shape and left.raw == right.raw, label)


def scalar(value):
    require(value.shape == () and value.dtype == "<f8" and value.finite, "Finite 0-D F64 scalar required")
    return value.values[0]


def npy(raw):
    require(raw[:6] == b"\x93NUMPY" and len(raw) >= 10, "NPY magic/header")
    version = tuple(raw[6:8])
    require(version in ((1, 0), (2, 0), (3, 0)), "Unsupported NPY version")
    size, offset = (struct.unpack("<H", raw[8:10])[0], 10) if version == (1, 0) else (
        struct.unpack("<I", raw[8:12])[0], 12)
    require(size <= 65536 and offset+size <= len(raw), "Bounded complete NPY header")
    header = ast.literal_eval(raw[offset:offset+size].decode("utf-8" if version == (3, 0) else "latin1").strip())
    require(isinstance(header, dict) and set(header) == {"descr", "fortran_order", "shape"},
            "Exact NPY header keys")
    require(type(header["fortran_order"]) is bool and isinstance(header["shape"], tuple), "NPY layout")
    dtype, shape = header["descr"], header["shape"]
    require(len(shape) <= 16 and all(type(n) is int and 0 <= n <= 10000000 for n in shape),
            "Bounded primitive NPY dimensions")
    fmt = format_for(dtype)
    count, width = math.prod(shape), struct.calcsize(fmt)
    require(all(type(n) is int and 0 <= n <= 10000000 for n in shape)
            and count*width <= 16*1024**2, "Bounded NPY shape")
    body = raw[offset+size:]
    require(len(body) == count*width, "NPY raw length differs")
    if header["fortran_order"] and len(shape) > 1 and count:
        strides, stride = [], 1
        for n in shape:
            strides.append(stride); stride *= n
        pieces = []
        for flat in range(count):
            remaining, index = flat, [0]*len(shape)
            for j in range(len(shape)-1, -1, -1):
                index[j], remaining = remaining % shape[j], remaining//shape[j]
            source = sum(i*s for i, s in zip(index, strides))*width
            pieces.append(body[source:source+width])
        body = b"".join(pieces)
    return Array(dtype, shape, body)


class Archive:
    """No extraction. Check complete members and bounded uncompressed storage."""
    def __init__(self, raw, limit=512*1024**2):
        self.raw, self.handle = raw, zipfile.ZipFile(io.BytesIO(raw))
        infos = self.handle.infolist()
        names = [item.filename for item in infos]
        require(len(names) == len(set(names)) and len(names) <= 10000, "ZIP member set")
        require(sum(item.file_size for item in infos) <= limit, "ZIP expanded byte bound")
        for item in infos:
            path = PurePosixPath(item.filename)
            require(not path.is_absolute() and ".." not in path.parts and not item.is_dir()
                    and path.as_posix() == item.filename and "\\" not in item.filename,
                    "Regular safe ZIP name required")
            require((item.external_attr >> 16) & 0o170000 != 0o120000, "ZIP symlink forbidden")
        require(self.handle.testzip() is None, "ZIP CRC failure")
        self.names = set(names)

    def read(self, name):
        require(name in self.names, "Missing ZIP member: "+name)
        return self.handle.read(name)

    def json(self, name):
        return json_bytes(self.read(name))

    def manifest(self, wrapped=False):
        value = self.json("FILE_MANIFEST.json")
        manifest = value["files"] if wrapped else value
        require(set(manifest) == self.names-{"FILE_MANIFEST.json"}, "Complete manifest member set differs")
        for name, expected in manifest.items():
            require(identity(self.read(name)) == expected, "Manifest identity differs: "+name)
        return manifest


def npz(raw, selected=None):
    archive = Archive(raw, 64*1024**2)
    require(all(name.endswith(".npy") for name in archive.names), "NPZ field names")
    names = {name[:-4]: name for name in archive.names}
    requested = set(names) if selected is None else set(selected)
    require(requested <= set(names), "Required NPZ fields missing")
    return {name: npy(archive.read(names[name])) for name in sorted(requested)}


def compare(reference, candidate, dtype):
    require(dtype in PROFILES, "Comparison storage profile")
    atol, rtol = PROFILES[dtype]
    if set(reference) != set(candidate):
        return dict(passed=False, reason="field_set", reference=sorted(reference),
                    candidate=sorted(candidate), tolerance=dict(atol=atol, rtol=rtol))
    fields = {}
    for name, left in reference.items():
        right = candidate[name]
        item = dict(reference=left.metadata, candidate=right.metadata)
        if left.shape != right.shape or left.dtype != right.dtype or not left.finite or not right.finite:
            item.update(passed=False, reason="shape_dtype_or_finite")
        else:
            difference = [abs(float(a)-float(b)) for a, b in zip(left.values, right.values)]
            allowed = [atol+rtol*abs(float(a)) for a in left.values]
            item.update(passed=all(d <= a for d, a in zip(difference, allowed)),
                max_absolute=max(difference, default=0.0),
                max_tolerance_fraction=max((d/a for d, a in zip(difference, allowed)), default=0.0),
                unequal_values=sum(a != b for a, b in zip(left.values, right.values)))
        fields[name] = item
    return dict(passed=all(item["passed"] for item in fields.values()), fields=fields,
                tolerance=dict(atol=atol, rtol=rtol))


def close_number(actual, expected, label):
    require(math.isfinite(actual) and math.isfinite(expected)
            and abs(actual-expected) <= 2e-14*(1+abs(actual)+abs(expected)), label)


def compare_record(observed, recorded):
    require(observed["passed"] == recorded["passed"]
            and observed.get("tolerance") == recorded.get("tolerance"), "Recorded numeric verdict/profile differs")
    if observed.get("reason") == "field_set":
        require(observed == recorded, "Recorded missing-field comparison differs")
        return
    require(set(observed["fields"]) == set(recorded["fields"]), "Recorded comparison fields differ")
    for name, item in observed["fields"].items():
        saved = recorded["fields"][name]
        for key in ("reference", "candidate", "passed"):
            require(item[key] == saved[key], "Recorded comparison identity/verdict differs")
        if "max_absolute" in item:
            require(item["unequal_values"] == saved["unequal_values"], "Unequal-word count differs")
            for key in ("max_absolute", "max_tolerance_fraction"):
                close_number(item[key], saved[key], "Recorded comparison metric: "+name+"/"+key)


def prefixed(arrays, prefix, names):
    return {name: arrays[prefix+name] for name in names}


def dyadic(shape, offset=1, dtype="<f8"):
    values = []
    for i in range(math.prod(shape)):
        value = ((37*i+offset) % 29)-14
        values.append((value if value else 1)/16)
    return array(dtype, shape, values)


def sum_arrays(left, right):
    require(left.dtype == right.dtype and left.shape == right.shape, "Sum layout")
    return array(left.dtype, left.shape, (a+b for a, b in zip(left.values, right.values)))


def branch_check(values, baseline, prefix=""):
    for kind in ("endpoint", "stage"):
        x, labels = values[prefix+kind+"_x"], values[prefix+kind+"_branch"]
        old = baseline[kind+"_branch"]
        require(x.dtype == "<f8" and labels.dtype == "|u1" and labels.shape == x.shape
                and x.finite, "Branch observable layout")
        exact(labels, old, "Baseline branch labels changed")
        require(all(label in (0, 1, 2, 3) for label in labels.values), "Unknown branch label")
        require(all((label == 0) == (value <= -0.5) and (label == 3) == (value >= 1.75)
                    for value, label in zip(x.values, labels.values)), "Endpoint branch geometry")


def objective_check(latent, seed, stored):
    require(latent.dtype == seed.dtype == "<f8" and latent.shape == seed.shape
            and latent.finite and seed.finite and len(latent.values) <= 32, "Fixed objective layout")
    products = [a*b for a, b in zip(latent.values, seed.values)]
    result = math.fsum(products)
    budget = 128*EPS*max(1.0, math.fsum(abs(value) for value in products))
    require(math.isfinite(stored) and abs(result-stored) <= budget, "Independent objective arithmetic")
    return dict(recomputed=result, recorded=stored, absolute_error=abs(result-stored), roundoff_budget=budget)
