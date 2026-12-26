"""Closed filesystem/source contracts for an owned diagnostic release.

No credential loader, provider module or network API is imported here.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

OWNED_HOME = Path("/home/qian-qi")
WORK = OWNED_HOME / "work/ndu-cloud-readiness-release-29c21622-20261226-v1"
SOURCE = WORK / "source"
STAGED = WORK / "candidate"
PYTHON_SHA256 = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
MAX_FILE = 4 * 1024 * 1024
MAX_SOURCE = 16 * 1024 * 1024
MAX_MEMBERS = 256


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       indent=2, allow_nan=False) + "\n").encode("utf-8")


def unique_object(items):
    value = {}
    for key, item in items:
        if key in value:
            raise ValueError("Duplicate JSON key")
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def relative(name):
    value = PurePosixPath(name)
    if (type(name) is not str or str(value) != name or value.is_absolute()
            or "\\" in name or any(x in ("", ".", "..", "__pycache__") for x in value.parts)):
        raise ValueError("Exact relative source path required")
    return name


def checked_parents(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Absolute canonical path required")
    for parent in (Path("/"), *reversed(path.parent.parents[:-1]), path.parent):
        info = parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.geteuid())
                or info.st_mode & 0o022):
            raise ValueError("Unsafe source or output ancestor")
    return path


def regular(path, expected=None, limit=MAX_FILE):
    path = checked_parents(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid()
                or before.st_nlink != 1 or before.st_mode & 0o022 or before.st_size > limit):
            raise ValueError("Unsafe owned regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        identity = lambda i: (i.st_dev, i.st_ino, i.st_size, i.st_mtime_ns, i.st_ctime_ns)
        if len(raw) > limit or identity(before) != identity(after) or identity(after) != identity(path.lstat()):
            raise ValueError("File changed while being read")
        if expected is not None and digest(raw) != expected:
            raise ValueError("Exact retained file SHA256 mismatch: " + str(path))
        return raw
    finally:
        os.close(fd)


def ensure_directory(path):
    path = Path(path)
    if path.exists():
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise ValueError("Private owned directory required")
        checked_parents(path / ".probe")
        return
    ensure_directory(path.parent)
    path.mkdir(mode=0o700)


def write_new(path, raw, mode=0o600):
    path = Path(path)
    ensure_directory(path.parent)
    checked_parents(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    if regular(path) != raw:
        raise ValueError("New file full readback mismatch")


def save(path, value):
    write_new(path, canonical(value))


def source_admission(source, expected_manifest_sha256):
    source = Path(source)
    manifest_raw = regular(source / "SOURCE_MANIFEST.json")
    if digest(manifest_raw) != expected_manifest_sha256:
        raise ValueError("Root-bound release source manifest required")
    manifest = parse(manifest_raw)
    if manifest.get("schema") != "cloud-readiness-release.source.v1":
        raise ValueError("Exact new release source schema required")
    expected = {r["path"]: r for r in manifest["files"]}
    if len(expected) != len(manifest["files"]) or not 1 <= len(expected) <= MAX_MEMBERS:
        raise ValueError("Source manifest member count")
    actual = set()
    total = 0
    for path in source.rglob("*"):
        if path.is_symlink():
            raise ValueError("No source symlinks")
        if path.is_file():
            actual.add(path.relative_to(source).as_posix())
    if actual != set(expected) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("Exact complete source directory required")
    for name, row in expected.items():
        raw = regular(source / relative(name), row["sha256"])
        if len(raw) != row["bytes"]:
            raise ValueError("Source byte count mismatch")
        total += len(raw)
    if total > MAX_SOURCE:
        raise ValueError("Source byte cap")
    executable = Path(sys.executable).resolve()
    if digest(executable.read_bytes()) != PYTHON_SHA256 or sys.version_info[:3] != (3, 14, 4):
        raise ValueError("Frozen stdlib interpreter identity")
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        raise ValueError("Use -I -S -B")
    return {"source_manifest_sha256": digest(manifest_raw), "members": len(expected) + 1,
            "payload_bytes": total, "python": str(executable), "python_sha256": PYTHON_SHA256}


def parent_contract(source=SOURCE):
    return parse(regular(Path(source) / "PARENTS.json"))


def one_replace(raw, old, new):
    old, new = old.encode(), new.encode()
    if raw.count(old) != 1:
        raise ValueError("One exact reviewed relocation required")
    return raw.replace(old, new)


def identity_digest(domain, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return digest(domain.encode("ascii") + b"\0" + raw)


def source_publication(source, admission):
    """Require the fixed actual Git publication, created later by root."""
    path = WORK / "ROOT_ACTUAL_SOURCE_PUBLICATION.json"
    raw = regular(path)
    value = parse(raw)
    import re
    if (value.get("schema") != "cloud-readiness-release.actual-publication.v1"
            or value.get("source_manifest_sha256") != admission["source_manifest_sha256"]
            or not re.fullmatch(r"[0-9a-f]{40}", str(value.get("commit")))
            or not re.fullmatch(r"[0-9a-f]{40}", str(value.get("tree")))
            or value.get("git_prefix") != "experiments/multimodal_output_portfolio/cloud_readiness_20261226/normal_release_v1/source"):
        raise ValueError("Actual new release source publication required")
    rows=value.get("files")
    if type(rows) is not list:raise ValueError("Publication rows required")
    mapped={relative(r["relative_path"]):r for r in rows}
    paths={x.relative_to(source).as_posix() for x in Path(source).rglob("*") if x.is_file()}
    if len(mapped)!=len(rows) or set(mapped)!=paths:raise ValueError("All published source rows required")
    for name,row in mapped.items():
        data=regular(Path(source)/name,row["sha256"])
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+bytes([0])+data).hexdigest()
        if (row.get("bytes")!=len(data) or row.get("git_blob_sha1")!=blob
                or row.get("git_path")!=value["git_prefix"]+"/"+name):
            raise ValueError("Published source byte/blob mismatch")
    return {"path":str(path),"sha256":digest(raw),"bytes":len(raw),
            "commit":value["commit"],"tree":value["tree"],"members":len(rows)}
