"""Bounded immutable source/control IO; no candidate import or scientific call."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import os
import stat
import struct
import zipfile
import hl_contract as C


def pin_bytes(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sha(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Complete lowercase SHA256")
    return value


def read(path, cap=C.FILE_CAP, expected=None):
    path = Path(path)
    st = path.stat()
    if path.is_symlink() or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > cap:
        raise ValueError("Bounded regular single-link immutable original")
    raw = path.read_bytes()
    end = path.stat()
    if (st.st_size, st.st_mtime_ns, st.st_ctime_ns) != (end.st_size, end.st_mtime_ns, end.st_ctime_ns):
        raise ValueError("Original changed during full read")
    pin = pin_bytes(raw)
    if len(raw) != st.st_size or (expected is not None and pin != expected):
        raise ValueError("Original full byte identity differs")
    return raw, pin


def stream_pin(path, cap):
    path = Path(path); st = path.stat()
    if path.is_symlink() or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > cap:
        raise ValueError("Bounded regular single-link archive")
    count = 0; digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk); count += len(chunk)
    end = path.stat()
    if count != st.st_size or (st.st_size, st.st_mtime_ns, st.st_ctime_ns) != (end.st_size, end.st_mtime_ns, end.st_ctime_ns):
        raise ValueError("Complete stable EOF required")
    return {"bytes": count, "sha256": digest.hexdigest()}


def public(value):
    """Explicit public JSON projection; typed journal is the original return."""
    if value is None or type(value) in (bool, int, str): return value
    if type(value) is float:
        return value if math.isfinite(value) else {"binary64_hex": struct.pack(">d", value).hex()}
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) in (tuple, list): return [public(v) for v in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: public(v) for k, v in value.items()}
    raise TypeError("Public summary requires an explicit supported projection")


def json_bytes(value):
    return (json.dumps(public(value), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sync_directory(path):
    """Persist a directory entry before issuing any successful receipt."""
    fd = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)


def durable_directory(path, *, parents=False, exist_ok=False):
    """Create each missing ancestor durably; never silently accept a symlink."""
    path = Path(path)
    if parents and not path.parent.exists():
        durable_directory(path.parent, parents=True, exist_ok=True)
    try:
        path.mkdir()
    except FileExistsError:
        if not exist_ok: raise
        st = path.lstat()
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError("Output parent must be a real directory")
        return
    sync_directory(path)
    sync_directory(path.parent)


def sync_file_and_parent(path):
    """Also used when adopting an unchanged helper's original output."""
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)
    sync_directory(path.parent)


def write(path, raw, cap=C.FILE_CAP):
    path = Path(path)
    if type(raw) is not bytes or len(raw) > cap:
        raise ValueError("Bounded complete output bytes")
    durable_directory(path.parent, parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sync_directory(path.parent)
    if path.read_bytes() != raw: raise OSError("Output full readback differs")
    return pin_bytes(raw)


class Writer:
    def __init__(self, root, cap=C.METADATA_CAP):
        self.root, self.cap, self.bytes, self.files = Path(root), cap, 0, []
    def raw(self, name, raw):
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts or len(str(rel)) > 240:
            raise ValueError("Confined finite output name")
        if self.bytes + len(raw) > self.cap: raise ValueError("Complete metadata budget")
        pin = write(self.root / rel, raw)
        self.bytes += len(raw); self.files.append({"name": str(rel), **pin})
        return pin
    def save(self, name, value): return self.raw(name, json_bytes(value))
    def reserve_file(self, maximum):
        if type(maximum) is not int or maximum < 0 or self.bytes + maximum > self.cap:
            raise ValueError("Reserve helper's whole possible file before it writes")
    def adopt_existing(self, name, cap=C.FILE_CAP):
        """Account for an original unchanged helper's create-only output."""
        if any(x["name"] == name for x in self.files):
            raise ValueError("No double accounting or rewritten original output")
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Confined existing helper output")
        sync_file_and_parent(self.root / rel)
        pin = stream_pin(self.root / rel, cap)
        if self.bytes + pin["bytes"] > self.cap:
            raise ValueError("Whole metadata and NPZ output budget")
        self.bytes += pin["bytes"]; self.files.append({"name": name, **pin})
        return pin


def load_pin(descriptor, cap=C.FILE_CAP):
    if (type(descriptor) is not dict or set(descriptor) != {"path", "bytes", "sha256"}
            or not Path(descriptor["path"]).is_absolute() or type(descriptor["bytes"]) is not int):
        raise ValueError("Exact absolute path/bytes/SHA original descriptor")
    sha(descriptor["sha256"])
    return read(descriptor["path"], cap, {k: descriptor[k] for k in ("bytes", "sha256")})


def source_map(root, expected):
    root = Path(root)
    raw, pin = read(root / "SOURCE_MANIFEST.json", C.SOURCE_BYTES_CAP)
    if pin["sha256"] != sha(expected): raise ValueError("Frozen complete source manifest")
    m = json.loads(raw); files = {"SOURCE_MANIFEST.json": pin}
    total = len(raw)
    for name, wanted in m["files"].items():
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts: raise ValueError("Source member confinement")
        member, actual = read(root / rel, C.SOURCE_BYTES_CAP, wanted)
        total += len(member); files[name] = actual
        if total > C.SOURCE_BYTES_CAP: raise ValueError("Whole source package byte cap")
    # No unmanifested Python/bytecode file can shadow an admitted module.
    trees = {Path(name).parts[0] for name in m["files"] if len(Path(name).parts) > 1}
    for name in trees:
        for item in (root / name).rglob("*"):
            if item.is_file() and (item.suffix in (".py", ".pyc", ".so")
                                  or "__pycache__" in item.parts):
                if item.relative_to(root).as_posix() not in files:
                    raise ValueError("Unmanifested executable dependency or bytecode")
    return {"manifest": pin, "files": files, "total_bytes": total}


def copy_sources(root, expected, writer):
    report = source_map(root, expected)
    for name, pin in report["files"].items():
        raw, _ = read(Path(root) / name, C.SOURCE_BYTES_CAP, pin)
        writer.raw("frozen_source/" + name, raw)
    return report


def unwrap_tool(value):
    if type(value) is not dict or value.get("isError") is True:
        raise ValueError("Successful complete original tool envelope")
    blocks = [x["text"] for x in value.get("content", ()) if x.get("type") == "text"]
    if len(blocks) != 1: raise ValueError("One complete JSON text result")
    return json.loads(blocks[0])


def archive_tree(root, destination, *, cap=C.ARM_ARCHIVE_CAP):
    """ZIP_STORED: the bound does not rely on favorable compression ratios."""
    root, destination = Path(root), Path(destination)
    durable_directory(destination.parent, parents=True, exist_ok=True)
    paths = tuple(sorted(p for p in root.rglob("*") if p.is_file()))
    if len(paths) > C.MAX_ARCHIVE_MEMBERS: raise ValueError("Archive member bound")
    inventory = []
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
        for path in paths:
            name = path.relative_to(root).as_posix()
            if len(name.encode("utf8")) > 240: raise ValueError("Archive name bound")
            pin = stream_pin(path, C.FILE_CAP)
            z.write(path, name)
            inventory.append({"name": name, **pin})
            if z.fp.tell() > cap: raise ValueError("Archive ceiling")
    sync_file_and_parent(destination)
    final = stream_pin(destination, cap)
    with zipfile.ZipFile(destination) as z:
        if z.namelist() != [x["name"] for x in inventory]: raise ValueError("Full archive inventory")
        for item in inventory:
            h = hashlib.sha256(); count = 0
            with z.open(item["name"]) as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk); count += len(chunk)
            if {"bytes": count, "sha256": h.hexdigest()} != {k: item[k] for k in ("bytes", "sha256")}:
                raise ValueError("ZIP complete member EOF/CRC/SHA differs")
    return {"archive": {"path": str(destination), **final}, "members": inventory,
            "full_member_SHA_EOF_CRC_readback": True, "compression": "ZIP_STORED"}
