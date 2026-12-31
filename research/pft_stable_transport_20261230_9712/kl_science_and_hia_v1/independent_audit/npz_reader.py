"""Bounded ZIP/NPY parsing; never imports NumPy or executes an NPY object."""
import ast
import hashlib
import io
import math
import struct
import zipfile
from f32_exact import require

MAX_FILE = 32 * 1024**2


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


class Npy:
    def __init__(self, shape, descr, payload):
        self.shape, self.descr, self.payload = shape, descr, payload

    def record(self):
        return {"shape": list(self.shape), "dtype": {"<f4": "float32", "<i8": "int64"}[self.descr],
                "bytes": len(self.payload), "sha256": digest(self.payload)}

    def row(self, index):
        require(len(self.shape) == 2 and 0 <= index < self.shape[0], "row_index")
        width = self.shape[1] * (4 if self.descr == "<f4" else 8)
        return self.payload[index*width:(index+1)*width]

    def int64(self):
        require(self.descr == "<i8" and len(self.shape) == 1, "int64_array_contract")
        return list(struct.unpack("<" + str(self.shape[0]) + "q", self.payload))


def npy(raw, expected):
    require(raw[:6] == b"\x93NUMPY" and len(raw) >= 10, "npy_magic")
    version = tuple(raw[6:8])
    require(version in ((1, 0), (2, 0)), "npy_version")
    offset = 10 if version == (1, 0) else 12
    size = int.from_bytes(raw[8:offset], "little")
    require(1 <= size <= 4096 and offset + size <= len(raw), "npy_header_cap")
    header = raw[offset:offset+size].decode("ascii")
    require(header.endswith("\n"), "npy_header_newline")
    tree = ast.parse(header.strip(), mode="eval")
    require(isinstance(tree.body, ast.Dict), "npy_header_dict")
    keys = [ast.literal_eval(k) for k in tree.body.keys]
    require(len(keys) == 3 and set(keys) == {"descr", "fortran_order", "shape"}, "npy_header_keys")
    value = ast.literal_eval(tree)
    shape, descr = value["shape"], value["descr"]
    require(value["fortran_order"] is False and descr in ("<f4", "<i8"), "npy_layout_dtype")
    require(type(shape) is tuple and 1 <= len(shape) <= 2 and all(type(n) is int and 1 <= n <= 50304 for n in shape), "npy_shape")
    payload = memoryview(raw)[offset+size:]
    require(len(payload) == math.prod(shape) * (4 if descr == "<f4" else 8), "npy_payload_length")
    result = Npy(shape, descr, payload)
    require(result.record() == expected, "npy_array_identity")
    return result


def npz(raw, expected, trace):
    trace["npz_archives_attempted"] += 1
    require(len(raw) <= 8*1024**2 and len(expected) == 3, "npz_budget_or_roster")
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == 3 and {x.filename for x in entries} == {k+".npy" for k in expected}, "npz_member_roster")
        require(sum(x.file_size for x in entries) <= 8*1024**2, "npz_expanded_cap")
        for entry in entries:
            require(not entry.is_dir() and entry.flag_bits & 1 == 0 and entry.compress_type in (0, 8), "npz_member_format")
            trace["npy_members_attempted"] += 1
            data = archive.read(entry)
            trace["npy_member_bytes_read"] += len(data)
            name = entry.filename[:-4]
            result[name] = npy(data, expected[name])
            trace["npy_members_completed"] += 1
    trace["npz_archives_completed"] += 1
    return result


def outer_zip(raw, inventory, trace):
    trace["outer_archives_attempted"] += 1
    require(len(raw) <= MAX_FILE and len(inventory) == 22, "outer_budget_or_inventory")
    expected = {x["name"]: x for x in inventory}
    require(len(expected) == len(inventory), "outer_inventory_duplicates")
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == len(expected) and {x.filename for x in entries} == set(expected), "outer_member_roster")
        require(sum(x.file_size for x in entries) <= MAX_FILE, "outer_expanded_cap")
        for entry in entries:
            name = entry.filename
            require(not name.startswith("/") and ".." not in name.split("/") and "\\" not in name and not entry.is_dir(), "outer_member_path")
            require(entry.flag_bits & 1 == 0 and entry.compress_type in (0, 8) and 0 <= entry.file_size <= MAX_FILE, "outer_member_format")
            trace["outer_members_attempted"] += 1
            data = archive.read(entry)
            trace["outer_member_bytes_read"] += len(data)
            require(identity(data) == {k: expected[name][k] for k in ("bytes", "sha256")}, "outer_member_identity")
            result[name] = data
            trace["outer_members_completed"] += 1
    trace["outer_archives_completed"] += 1
    return result
