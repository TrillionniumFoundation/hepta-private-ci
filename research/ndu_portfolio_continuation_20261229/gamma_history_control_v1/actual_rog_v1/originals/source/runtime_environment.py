"""Bounded file and NumPy metadata observations; no Gamma/model operations."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys

MAX_FILE = 64 << 20
MAX_TOTAL = 512 << 20

def need(ok, code):
    if not ok:
        raise ValueError(code)

def raw(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def read(path, cap=MAX_FILE):
    fd, first, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "REGULAR_FILE_CAP")
        while len(data) <= before.st_size:
            block = os.read(fd, min(65536, before.st_size + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(len(data) == before.st_size and all(
            getattr(before, k) == getattr(after, k) == getattr(named, k) for k in keys),
            "STABLE_FILE_BYTES")
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
    if first:
        raise first[0].with_traceback(first[1])
    return bytes(data)

def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())

def pin(path):
    p = Path(path).resolve(strict=True)
    row = identity(read(p))
    row["path"] = str(p)
    return row

def observe():
    # Only the declared package is imported; no array, kernel, model or test is called.
    import numpy as np
    root = Path(np.__file__).resolve(strict=True).parent
    need(sys.byteorder == "little" and sys.float_info.radix == 2
         and sys.float_info.mant_dig == 53 and sys.float_info.max_exp == 1024,
         "LITTLE_ENDIAN_BINARY64")
    dtype = np.dtype("float64")
    need(dtype.itemsize == 8, "NUMPY_F64_ITEMSIZE")
    paths, modules = set(), []
    for name, module in sorted(tuple(sys.modules.items())):
        if name == "numpy" or name.startswith("numpy."):
            filename = getattr(module, "__file__", None)
            if filename:
                p = Path(filename).resolve(strict=True)
                need(p == root or root in p.parents, "NUMPY_MODULE_ORIGIN")
                paths.add(str(p))
                modules.append(dict(module=name, path=str(p)))
    need(any("_multiarray_umath" in row["module"] for row in modules),
         "LOADED_MULTIARRAY_BINARY")
    # Mapped NumPy-owned shared libraries include bundled BLAS if it is mapped.
    fd, maps, first = None, bytearray(), None
    try:
        fd = os.open("/proc/self/maps", os.O_RDONLY | os.O_NOFOLLOW)
        while len(maps) <= 2 << 20:
            part = os.read(fd, min(65536, (2 << 20) + 1 - len(maps)))
            if not part:
                break
            maps.extend(part)
        need(len(maps) <= 2 << 20, "MAPS_CAP")
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
    if first:
        raise first[0].with_traceback(first[1])
    sibling = root.parent / "numpy.libs"
    for line in bytes(maps).decode("utf-8").splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[5].startswith("/"):
            p = Path(fields[5])
            if root in p.parents or sibling in p.parents:
                paths.add(str(p.resolve(strict=True)))
    need(len(paths) <= 256, "NUMPY_ORIGIN_COUNT")
    files = [pin(p) for p in sorted(paths)]
    need(sum(row["bytes"] for row in files) <= MAX_TOTAL, "NUMPY_ORIGIN_TOTAL")
    return dict(python=pin(Path(sys.executable).resolve()), python_version=sys.version,
                numpy_version=np.__version__, numpy_file=str(root / "__init__.py"),
                byteorder=sys.byteorder, float64_itemsize=dtype.itemsize,
                modules=modules, files=files, explicit_numpy_imports=1,
                explicit_Torch_imports=0, Gamma_imports=0, model_calls=0)

def verify(saved):
    need(pin(Path(sys.executable).resolve()) == saved["python"]
         and sys.version == saved["python_version"], "PYTHON_IDENTITY_CHANGED")
    now = [pin(row["path"]) for row in saved["files"]]
    need(now == saved["files"], "NUMPY_DEPENDENCY_IDENTITY_CHANGED")
    return dict(python=saved["python"], python_version=sys.version,
                numpy_version_observed_at_build=saved["numpy_version"],
                files=now, reimported_package=False)

def put(path, data, cap=2 << 20):
    need(type(data) is bytes and len(data) <= cap, "CONTROL_FILE_CAP")
    fd, first = None, None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        left = memoryview(data)
        while left:
            n = os.write(fd, left)
            need(n > 0, "SHORT_WRITE")
            left = left[n:]
        os.fsync(fd)
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
    if first:
        raise first[0].with_traceback(first[1])
