"""Small create-only metadata writer, with short-write handling and readback."""
import hashlib
import json
import os
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_bytes(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    failure = None
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if type(n) is not int or not 0 < n <= len(view):
                raise OSError("short-write made no valid progress")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        failure = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if failure is None:
                failure = error
    if failure is not None:
        raise failure
    if path.read_bytes() != raw:
        raise OSError("complete file readback differs")


def write_json(path, value):
    write_bytes(path, (json.dumps(value, ensure_ascii=False, sort_keys=True,
                                indent=2, allow_nan=False) + "\n").encode())


def file_manifest(root, excluded=()):
    root = Path(root)
    rows = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("symlink in artifact closure")
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            if relative in excluded:
                continue
            if len(rows) >= 2048:
                raise ValueError("artifact count cap")
            rows[relative] = {"bytes": path.stat().st_size, "sha256": digest(path)}
    return {"schema": "ndu.synthetic.file-manifest.v1", "files": rows}


def verify_source(root, expected):
    root = Path(root).resolve(strict=True)
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("source manifest identity")
    manifest = json.loads(raw)
    members = manifest["members"]
    if type(members) is not dict or len(members) > 64:
        raise ValueError("bounded flat source closure")
    entries = list(root.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError("source closure must contain only flat regular files")
    actual = {p.name for p in entries}
    if actual != set(members) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("source member set")
    for name, row in members.items():
        if Path(name).name != name or root.joinpath(name).is_symlink():
            raise ValueError("flat regular source files required")
        path = root / name
        if path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError("source bytes differ: " + name)
    return manifest
