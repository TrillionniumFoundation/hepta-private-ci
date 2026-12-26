"""Bounded standard-library artifact I/O; no scientific module is imported."""
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import struct
import zipfile

PROFILE = "hepta.hcsn.qvi.floor400.v1.rust-carry.ipc-hia-u8-u32.innovation.cap40"
ELF_SHA = "d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68"
MODEL_ID = "d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9"
POLICY_ID = "cab6665c8753aa58e7739ee3c3a7782bb29d089f54e486156b927b0785136f74"
ARRAY_SHA = "f895b11e9c9915d82e3bc5ea9a835fa9a971152d61e1b19bc0058130975f4d0f"
INTEGRATION_SHA = "e46696a223d6c1717896656e4bca4a7c2021771a812f813af124e65407b6b631"
CLOSURE_SHA = "dabd78d6b1fe55c0f56210396271f54b8b3b01a09074e126e075e7b4c111b269"
NPZ_REFERENCE_SHA = "37f74d9a9ea8c7ac3bcbbb62233c6a24bcc421f938935e09330619a0db4328b7"
OLD_RESULT_SHA = "bdb26335234f522cf9204358fdd9e5e425857dd1170028f301dd33da4da11960"
WORKLOAD_SHA = "9fe4f239fbb5e62b484f1aa0994367ed4b3d7b09caf70b623ffd8525138d28b0"
SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "body": (76,),
          "adapter": (8, 6), "driver_raw": (2, 5), "actor_w": (15, 3),
          "actor_b": (3,), "head_w": (8, 42), "head_b": (42,)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked(data, expected, size=None):
    if sha(data) != expected or (size is not None and len(data) != size):
        raise ValueError("retained byte identity differs")
    return data


def read_bounded(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("artifact exceeds its declared byte cap")
    return data


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def npy_words(data, shape):
    if data[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("only the retained little-endian NPY v1 representation is admitted")
    length = int.from_bytes(data[8:10], "little")
    if length > 1024:
        raise ValueError("NPY header exceeds bound")
    header = ast.literal_eval(data[10:10 + length].decode("ascii"))
    raw = data[10 + length:]
    if (header != {"descr": "<f8", "fortran_order": False, "shape": tuple(shape)}
            or len(raw) != math.prod(shape) * 8):
        raise ValueError("original array shape, dtype or order differs")
    if any(not math.isfinite(x[0]) for x in struct.iter_unpack("<d", raw)):
        raise ValueError("nonfinite retained model array")
    return raw


def retained_arrays(data):
    checked(data, ARRAY_SHA, 1063838)
    result = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for key, shape in SHAPES.items():
            result[key] = npy_words(archive.read("candidate_2_parameter_" + key + ".npy"), shape)
        for key, shape in (("observed", (2, 64)), ("mean", (64,)),
                           ("visible_kernel_weight", (15, 2)), ("visible_kernel_bias", (2,))):
            result[key] = npy_words(archive.read(key + ".npy"), shape)
    return result


def check_manifest(root, expected):
    root = Path(root)
    raw = checked(read_bounded(root / "PAYLOAD_MANIFEST.json", 1048576), expected)
    manifest = json.loads(raw)
    actual = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
    names = sorted([row["path"] for row in manifest["files"]] + ["PAYLOAD_MANIFEST.json"])
    if actual != names or len(names) != len(set(names)):
        raise ValueError("package membership differs")
    for row in manifest["files"]:
        name = Path(row["path"])
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("unsafe package member")
        checked(read_bounded(root / name, row["bytes"]), row["sha256"], row["bytes"])
    return manifest


def source_identity(root, expected):
    root = Path(root)
    raw = checked(read_bounded(root / "SOURCE_MANIFEST.json", 1048576), expected)
    manifest = json.loads(raw)
    for row in manifest["execution_files"]:
        name = Path(row["path"])
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("unsafe frozen source member")
        checked(read_bounded(root / name, row["bytes"]), row["sha256"], row["bytes"])
    return {"manifest_sha256": expected, "files": len(manifest["execution_files"])}
