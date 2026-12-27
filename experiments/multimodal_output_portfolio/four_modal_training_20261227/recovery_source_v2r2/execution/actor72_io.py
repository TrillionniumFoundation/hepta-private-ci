"""Bounded ordinary-file identities, create-only originals, and complete archives.

Only stdlib is imported. A failed write/archive preserves its actual prefix;
the caller must not relabel a later readback as successful scientific execution.
"""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

META_CAP = 16 << 20
MAX_FILES = 4096


def plain(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if value is None or type(value) in (str, bool, int, float):
        return value
    if type(value) in (tuple, list):
        return [plain(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: plain(v) for k, v in value.items()}
    raise TypeError("Only explicitly plain metadata, never opaque model objects")


def encoded(value):
    raw = (json.dumps(plain(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > META_CAP:
        raise ValueError("Fixed complete metadata byte bound")
    return raw


def write_all(fd, raw):
    view = memoryview(raw)
    while view:
        n = os.write(fd, view)
        if type(n) is not int or not 0 < n <= len(view):
            raise OSError("Nonprogressing or invalid write")
        view = view[n:]


def write(path, raw):
    p = Path(path)
    if type(raw) is not bytes or any(x.is_symlink() for x in (p, *p.parents)):
        raise ValueError("Explicit bytes and nonsymlink owned path")
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    failure = None
    try:
        write_all(fd, raw); os.fsync(fd)
    except BaseException as e:
        failure = e
    finally:
        try: os.close(fd)
        except BaseException as e:
            if failure is None: failure = e
    if failure is not None: raise failure
    observed = read(p, len(raw))
    if observed != raw: raise OSError("Complete create-only readback differs")
    fd = os.open(p.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return identity(raw)


def save(path, value):
    return write(path, encoded(value))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)


def _open(path, cap):
    p = Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p, *p.parents)):
        raise ValueError("Absolute nonsymlink original required")
    f = p.open("rb")
    try:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError("Bounded single-link regular original")
    except BaseException:
        f.close(); raise
    return f, before


def read(path, cap, expected=None):
    f, before = _open(path, cap)
    with f:
        raw = f.read(cap + 1); after = os.fstat(f.fileno())
    if len(raw) != before.st_size or _token(before) != _token(after):
        raise ValueError("Original changed during bounded read")
    if expected is not None and identity(raw) != expected:
        raise ValueError("Original bytes differ from fixed complete identity")
    return raw


def record(path, cap=2 << 30):
    f, before = _open(path, cap)
    h = hashlib.sha256(); count = 0
    with f:
        while block := f.read(1 << 20):
            h.update(block); count += len(block)
        after = os.fstat(f.fileno())
    if count != before.st_size or _token(before) != _token(after):
        raise ValueError("Original changed during streaming hash")
    return {"bytes": count, "sha256": h.hexdigest()}


def relative(name):
    if type(name) is not str or not name or len(name) > 512:
        raise ValueError("Bounded relative member name")
    p = Path(name)
    if p.is_absolute() or ".." in p.parts or p.as_posix() != name or "\\" in name:
        raise ValueError("Canonical relative member")
    return p


def inventory(root, cap=2 << 30):
    root = Path(root)
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError("Owned regular directory")
    rows = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink(): raise ValueError("No output/source symlinks")
        if p.is_file():
            if len(rows) >= MAX_FILES: raise ValueError("Fixed retained member bound")
            rows[p.relative_to(root).as_posix()] = record(p, cap)
    return rows


def manifest(root, filename, expected):
    root = Path(root)
    raw = read(root / filename, 1 << 20)
    if identity(raw)["sha256"] != expected: raise ValueError("Frozen manifest hash differs")
    row = json.loads(raw); files = row["files"]
    if type(files) is not dict or not 1 <= len(files) <= 192:
        raise ValueError("Finite exact source closure")
    observed = inventory(root, 1 << 20)
    if set(observed) != set(files) | {filename}:
        raise ValueError("Complete frozen membership differs")
    for name, pin in files.items():
        relative(name)
        if observed[name] != pin: raise ValueError("Frozen member differs: " + name)
    return files


def copy_members(root, target, files, filename):
    target = Path(target)
    target.mkdir(parents=False, exist_ok=False)
    for name in (*files, filename):
        relative(name)
        raw = read(Path(root) / name, 1 << 20, files.get(name))
        write(target / name, raw)
    return target


def stream_identity(stream, cap):
    h = hashlib.sha256(); count = 0
    while block := stream.read(1 << 20):
        count += len(block)
        if count > cap: raise ValueError("Archive member exceeds its declared bound")
        h.update(block)
    return {"bytes": count, "sha256": h.hexdigest()}


def verify_archive(root, archive, wanted, cap):
    """Stream each whole archived member through EOF/CRC and compare live words."""
    root, archive = Path(root), Path(archive)
    actual_archive = record(archive, cap)
    if wanted is not None and actual_archive != wanted:
        raise ValueError("Complete archive identity differs")
    mfraw = read(root / "FILE_MANIFEST.json", META_CAP)
    mf = json.loads(mfraw)
    if set(mf) != {"files", "inventory_errors"} or mf["inventory_errors"] != []:
        raise ValueError("Complete successful prefix manifest required")
    files = mf["files"]
    if type(files) is not dict or len(files) >= MAX_FILES:
        raise ValueError("Finite exact archive members")
    live = inventory(root, cap)
    if live != dict(files, **{"FILE_MANIFEST.json": identity(mfraw)}):
        raise ValueError("Expanded prefix differs from frozen archive manifest")
    with zipfile.ZipFile(archive, "r") as z:
        infos = z.infolist(); names = [i.filename for i in infos]
        if len(names) != len(set(names)) or set(names) != set(live):
            raise ValueError("Complete archive membership, without duplicates")
        for info in infos:
            relative(info.filename)
            pin = live[info.filename]
            if info.is_dir() or info.file_size != pin["bytes"] or info.flag_bits & 1:
                raise ValueError("Regular unencrypted complete archive member")
            with z.open(info, "r") as stream:
                if stream_identity(stream, pin["bytes"]) != pin:
                    raise ValueError("Archived member SHA/EOF differs: " + info.filename)
    return {"archive_record": actual_archive, "manifest": identity(mfraw),
            "members": len(live), "full_member_sha_and_eof_crc_checked": True}


def preserve(root, archive, cap):
    """Attempt full failure-prefix preservation as well as successful archives."""
    root, archive = Path(root), Path(archive)
    errors, files = [], {}
    paths = []
    try:
        paths = sorted(root.rglob("*"))
        if len(paths) > MAX_FILES * 2: raise ValueError("Bounded prefix entry inventory")
    except BaseException as e: error_row(errors, "inventory", e)
    for p in paths:
        try:
            if p.is_symlink(): raise ValueError("Output symlink cannot enter an original archive")
            if p.is_file():
                if len(files) >= MAX_FILES: raise ValueError("Fixed retained file count")
                files[p.relative_to(root).as_posix()] = record(p, cap)
        except BaseException as e: error_row(errors, "inventory_member:" + str(p.relative_to(root)), e)
    try: save(root / "FILE_MANIFEST.json", {"files": files, "inventory_errors": list(errors)})
    except BaseException as e: error_row(errors, "manifest", e)
    try:
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
            for name in (*files, "FILE_MANIFEST.json"):
                try:
                    if z.fp.tell() + (root / name).stat().st_size + 131072 > cap:
                        raise ValueError("Fixed archive physical cap before next member")
                    z.write(root / name, name)
                except BaseException as e:
                    error_row(errors, "member:" + name, e); break
        fd = os.open(archive, os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
    except BaseException as e: error_row(errors, "archive_write_close", e)
    observed = None; checked = None
    try: observed = record(archive, cap)
    except BaseException as e: error_row(errors, "archive_identity", e)
    if not errors:
        try: checked = verify_archive(root, archive, observed, cap)
        except BaseException as e: error_row(errors, "archive_verify", e)
    return {"archive": str(archive), "archive_record": observed,
            "preservation_passed": not errors, "within_fixed_cap": observed is not None,
            "full_member_sha_and_eof_crc_checked": checked is not None,
            "verification": checked, "errors": errors, "partial_originals_preserved": True,
            "archive_compression": "ZIP_STORED"}


def error_row(rows, stage, error):
    rows.append({"stage": stage, "type": type(error).__name__, "message": str(error)})
