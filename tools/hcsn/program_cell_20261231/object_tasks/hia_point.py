"""Exact points through the existing HIA binary64 affine kernel.

Trusted build and artifact digests must arrive independently of this package.
Python validates and transports; the native fold performs the affine arithmetic.
"""
import ctypes
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import platform
import stat
import struct
import sys
import threading

from ..numeric import _unique_object
from .objects import _int
from .policy import Model

PROFILE = "hepta.object-task.hia-point-binary64.v1"
COMPILER_REPOSITORY = "TrillionniumFoundation/Hepta"
COMPILER_COMMIT = "dc7c2d68440cc030426054e19665b6f20a85290a"
KERNEL_SHA256 = "c0f554877f0d6acb229963bf36430932620aa115714245c3ecdecc137c8e5460"
KERNEL_BYTES = 35002
TARGET = "x86_64-unknown-linux-gnu"
EXTENT = 1048576
_IMAGE_LOCK = threading.RLock()
_IMAGES = {}


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _digest(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("independently trusted lowercase SHA256 required")
    return value


def _host():
    if (platform.system() != "Linux"
            or platform.machine().lower() not in {"x86_64", "amd64"}
            or sys.byteorder != "little"
            or ctypes.sizeof(ctypes.c_void_p) != 8 or ctypes.sizeof(ctypes.c_long) != 8):
        raise ValueError("point ABI requires Linux x86-64 little-endian LP64")


def _read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= limit:
            raise ValueError("bounded nonempty regular input required")
        raw = source.read(limit + 1)
        after = os.fstat(source.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if (len(raw) != before.st_size
            or any(getattr(before, f) != getattr(after, f) for f in fields)):
        raise ValueError("input changed while reading")
    return raw


def recipe():
    """Recompute the consumer recipe; it grants no artifact authority."""
    here = Path(__file__).resolve().parent
    files = {"hia_point.py": here / "hia_point.py",
             "hia_point_build.py": here / "hia_point_build.py",
             "policy.py": Path(inspect.getfile(Model)),
             "objects.py": Path(inspect.getfile(_int)),
             "numeric.py": here.parent / "numeric.py"}
    return {"schema": PROFILE, "compiler_repository": COMPILER_REPOSITORY,
            "compiler_commit": COMPILER_COMMIT, "target": TARGET,
            "kernel_sha256": KERNEL_SHA256, "kernel_bytes": KERNEL_BYTES,
            "source_module": "binary64_affine", "symbol": "f0",
            "foreign_buffer_exports": [["f0", EXTENT]],
            "abi": "borrowed-bytes-u64-status-upper32-core-u32-lower32",
            "consumer_sources": {name: _sha(_read(path, 1048576))
                                 for name, path in files.items()}}


def _binding(model):
    if type(model) is not Model:
        raise ValueError("exact immutable object-task Model required")
    raw = model.dumps()
    if Model.loads(raw).dumps() != raw:
        raise ValueError("canonical validated Model required")
    values = struct.unpack("<10f", model.point_bytes)
    prefixes = tuple(struct.pack("<Q8d", 2, 0.0, *values[i:i+5], 0.0, 0.0)
                     for i in (0, 5))
    binding = {"schema": PROFILE + ".model-binding", "model_id": model.identity,
               "model_sha256": _sha(raw), "program_id": model.program.identity,
               "point_sha256": _sha(model.point_bytes),
               "point_f32_le": model.point_bytes.hex(),
               "row_prefixes_hex": [row.hex() for row in prefixes]}
    return raw, prefixes, binding


def _image(raw):
    """Keep a sealed private image alive; never reopen the mutable source path."""
    import fcntl
    key = _sha(raw)
    with _IMAGE_LOCK:
        if key in _IMAGES:
            return _IMAGES[key][0]
        fd = os.memfd_create("hepta-point-affine", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
        try:
            with os.fdopen(fd, "wb", closefd=False) as output:
                output.write(raw)
                output.flush()
            seals = (fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW
                     | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
            if fcntl.fcntl(fd, fcntl.F_GET_SEALS) & seals != seals:
                raise ValueError("native image could not be sealed")
            library = ctypes.CDLL("/proc/self/fd/" + str(fd),
                                  mode=os.RTLD_LOCAL | os.RTLD_NOW)
        except BaseException:
            os.close(fd)
            raise
        # Retain fd for process lifetime: dlopen paths cannot name a new image.
        _IMAGES[key] = (library, fd)
        return library


class NativePointHead:
    """Cold-load one generic image and bind one exact immutable Model.

    expected_* MUST come from an independently frozen build/publication record,
    never by reading build.json in the directory being admitted.
    entry exposes the original generic ABI for separate ABI qualification only.
    """

    def __init__(self, build_directory, model, *, expected_build_sha256,
                 expected_artifact_sha256):
        _host()
        expected_build_sha256 = _digest(expected_build_sha256)
        expected_artifact_sha256 = _digest(expected_artifact_sha256)
        model_raw, prefixes, binding = _binding(model)
        directory = Path(build_directory).resolve(strict=True)
        manifest = _read(directory / "build.json", 2097152)
        if _sha(manifest) != expected_build_sha256:
            raise ValueError("build manifest is not the independently trusted one")
        record = json.loads(manifest, object_pairs_hook=_unique_object)
        if (type(record) is not dict or record.get("schema") != PROFILE + ".build"
                or record.get("recipe") != recipe()):
            raise ValueError("point consumer/compiler/source recipe mismatch")
        source = _read(directory / "binary64_affine.hepta", KERNEL_BYTES)
        core = _read(directory / "checked_core.json", 16777216)
        image = _read(directory / "binary64_affine.so", 67108864)
        build, compiler = record.get("build"), record.get("compiler")
        if (type(build) is not dict or type(compiler) is not dict
                or len(source) != KERNEL_BYTES or _sha(source) != KERNEL_SHA256
                or _sha(core) != record.get("checked_core_sha256")
                or _sha(image) != expected_artifact_sha256
                or record.get("artifact_sha256") != expected_artifact_sha256
                or record.get("artifact_bytes") != len(image)
                or compiler.get("repository") != COMPILER_REPOSITORY
                or compiler.get("head") != COMPILER_COMMIT
                or compiler.get("unselected_fresh_process") is not True
                or compiler.get("tracked_clean") is not True
                or build.get("artifact_sha256") != expected_artifact_sha256
                or build.get("artifact_bytes") != len(image)
                or build.get("core_sha256") != _sha(core)
                or build.get("implementation_sha256") != compiler.get("implementation_sha256")
                or build.get("status") != "native_emitted_not_executed"
                or build.get("target") != TARGET or build.get("kind") != "shared"
                or build.get("exports") != ["f0"]
                or build.get("foreign_buffer_exports") != [["f0", EXTENT]]):
            raise ValueError("point artifact or checked build identity mismatch")
        library = _image(image)
        entry = library.f0
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        entry.restype = ctypes.c_uint64
        self._model_raw, self._prefixes = model_raw, prefixes
        self._binding_raw = json.dumps(binding, sort_keys=True, separators=(",", ":"))
        self._manifest = manifest
        self.library, self.entry = library, entry
        self._lock, self._calls = threading.RLock(), 0

    @property
    def binding(self):
        return json.loads(self._binding_raw)

    @property
    def receipt(self):
        return json.loads(self._manifest, object_pairs_hook=_unique_object)

    @property
    def calls(self):
        with self._lock:
            return self._calls

    def point(self, model, bounds):
        with self._lock:
            if type(model) is not Model or model.dumps() != self._model_raw:
                raise ValueError("point binding belongs to another Model")
            if type(bounds) is not tuple or len(bounds) != 4:
                raise ValueError("immutable four-coordinate bounds required")
            x0, y0, x1, y1 = (_int(v, -16384, 16384) for v in bounds)
            if x1 <= x0 or y1 <= y0:
                raise ValueError("positive bounds required")
            # Integer -> F64 and F32 -> F64 transport are exact in this domain.
            features = struct.pack("<7d", x0, x1, y0, y1, 1, 0, 0)
            result = []
            for prefix in self._prefixes:
                frame = prefix + features
                source = ctypes.create_string_buffer(frame, len(frame))
                output = ctypes.create_string_buffer(b"\xa5" * 8, 8)
                workspace = ctypes.create_string_buffer(2176)
                status = int(self.entry(source, 128, output, 8, workspace, 2176))
                self._calls += 1
                if status >> 32 or (status & 0xffffffff) != 8:
                    raise ValueError("HIA affine ABI/Core rejected: " + hex(status))
                result.append(struct.unpack("<d", output.raw)[0])
            x, y = result
            if not (math.isfinite(x) and math.isfinite(y) and x0 < x < x1 and y0 < y < y1):
                raise ValueError("native point is not finite and strictly interior")
            return x, y
