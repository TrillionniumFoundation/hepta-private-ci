"""Bounded, strict custody primitives. No compiler, native or model imports."""
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

MIB = 1024 * 1024
RAW_CAP = 16 * MIB
FILE_CAP = 3 * MIB
FILE_COUNT_CAP = 1024


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strict(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def bad(token):
        raise ValueError("nonfinite JSON constant: " + token)
    def finite(token):
        value=float(token)
        need(math.isfinite(value),"nonfinite JSON exponent")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad,parse_float=finite)


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def relpath(name):
    need(type(name) is str and "\\" not in name and "\0" not in name, "relative path string")
    path = PurePosixPath(name)
    need(not path.is_absolute() and path.as_posix() == name
         and path.parts and all(p not in ("", ".", "..") for p in path.parts), "canonical relative path")
    return path


def read(path, maximum=FILE_CAP, *, runtime=False):
    path = Path(path)
    if runtime:
        path = path.resolve(strict=True)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum
         and (runtime or before.st_nlink == 1), "bounded ordinary file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        raw = stream.read(maximum + 1)
        closed = os.fstat(stream.fileno())
    after = path.lstat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(key(before) == key(opened) == key(closed) == key(after)
         and len(raw) == before.st_size, "file changed while reading")
    return raw


def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def pin(path, wanted, maximum=FILE_CAP, *, runtime=False):
    need(type(wanted) is dict and type(wanted.get("bytes")) is int
         and type(wanted.get("sha256")) is str, "typed identity")
    raw = read(path, maximum, runtime=runtime)
    need(identity(raw) == {k: wanted[k] for k in ("bytes", "sha256")}, "identity mismatch: " + str(path))
    return raw


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw, maximum=FILE_CAP):
    path = Path(path)
    need(type(raw) is bytes and len(raw) <= maximum, "output byte bound")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path, maximum) == raw, "whole output readback")
    sync_dir(path.parent)
    return identity(raw)


def write_json(path, obj, maximum=FILE_CAP):
    return write(path, canonical(obj), maximum)


def inventory(root, maximum=RAW_CAP, *, fsync=False):
    root = Path(root)
    need(root.is_dir() and not root.is_symlink(), "ordinary tree root")
    rows, total = [], 0
    for path in sorted(root.rglob("*")):
        info = path.lstat()
        need(not stat.S_ISLNK(info.st_mode), "no tree symlinks")
        if stat.S_ISDIR(info.st_mode):
            continue
        raw = read(path)
        total += len(raw)
        need(total <= maximum and len(rows) < FILE_COUNT_CAP, "tree count/byte bound")
        if fsync:
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
        rows.append({"path": path.relative_to(root).as_posix(), **identity(raw)})
    return rows


def input_guard(inputs, binding, binding_sha):
    binding_path = inputs / "EXECUTION_BINDING_R1.private.json"
    need(sha(read(binding_path)) == binding_sha, "binding unchanged")
    wanted = binding["files"]
    need(type(wanted) is dict, "closed input manifest")
    actual = {row["path"]: {k: row[k] for k in ("bytes", "sha256")}
              for row in inventory(inputs)}
    need(actual.pop("EXECUTION_BINDING_R1.private.json") == identity(read(binding_path)), "binding identity")
    need(actual == wanted, "entire input namespace and bytes")
    expected_dirs = {"."}
    for name in wanted:
        relative = relpath(name)
        expected_dirs.update(p.as_posix() for p in relative.parents)
    actual_dirs = {"."} | {p.relative_to(inputs).as_posix() for p in inputs.rglob("*") if p.is_dir()}
    need(actual_dirs == expected_dirs, "entire input directory namespace")
    return actual


def close_zip(root, output, names, check_wall):
    """No compression-ratio assumption; raw and final archive caps both apply."""
    need(len(names) == len(set(names)) < FILE_COUNT_CAP, "unique archive inventory")
    rows, total = [], 0
    for name in names:
        relpath(name)
        raw = read(root / name)
        total += len(raw)
        need(total <= RAW_CAP, "archive raw cap")
        with (root / name).open("rb") as stream:
            os.fsync(stream.fileno())
        rows.append({"path": name, **identity(raw)})
        check_wall()
    index = canonical({"schema": "forecast.closed-members.r1", "files": rows})
    need(total + len(index) <= RAW_CAP, "index included in raw cap")
    with output.open("xb") as target:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for row in rows:
                info = zipfile.ZipInfo(row["path"], (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100600 << 16
                z.writestr(info, pin(root / row["path"], row))
                check_wall()
            z.writestr("CLOSED_MEMBER_INDEX.json", index)
        target.flush()
        os.fsync(target.fileno())
    need(output.stat().st_size <= RAW_CAP, "closed ZIP cap")
    with zipfile.ZipFile(output) as z:
        need(z.namelist() == names + ["CLOSED_MEMBER_INDEX.json"]
             and z.testzip() is None, "archive exact set/order/CRC")
        need(z.read("CLOSED_MEMBER_INDEX.json") == index, "archive index readback")
        for row in rows:
            need(z.read(row["path"]) == pin(root / row["path"], row), "archive full byte readback")
            check_wall()
    for directory in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True):
        sync_dir(directory)
    sync_dir(root)
    sync_dir(output.parent)
    return {**identity(read(output, RAW_CAP)), "members": len(rows) + 1,
            "raw_payload_bytes": total, "full_member_readback": True}
