"""Standard-library-only create-only outer I/O; no numerical module imports."""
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
    error = None
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if type(n) is not int or not 0 < n <= len(view):
                raise OSError("non-progressing metadata write")
            view = view[n:]
        os.fsync(fd)
    except BaseException as exc:
        error = exc
    finally:
        try: os.close(fd)
        except BaseException as exc:
            if error is None: error = exc
    if error is not None: raise error
    if path.read_bytes() != raw: raise OSError("metadata readback")


def write_json(path, value):
    write_bytes(path, (json.dumps(value, sort_keys=True, ensure_ascii=False,
                                indent=2, allow_nan=False) + "\n").encode())


def checked_members(root, manifest_name, expected):
    root = Path(root).resolve(strict=True)
    raw = (root / manifest_name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("manifest identity: " + manifest_name)
    manifest = json.loads(raw)
    members = manifest["members"]
    entries = list(root.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError("flat regular closure required")
    if {p.name for p in entries} != set(members) | {manifest_name}:
        raise ValueError("complete member set")
    for name, row in members.items():
        path = root / name
        if Path(name).name != name or path.stat().st_size != row["bytes"] or digest(path) != row["sha256"]:
            raise ValueError("member identity: " + name)
    return raw, manifest


def inventory(root, excluded=()):
    root = Path(root)
    rows = {}
    total = 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink(): raise ValueError("artifact symlink")
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel in excluded: continue
            size = p.stat().st_size
            total += size
            if len(rows) >= 2048 or total > 160 << 20:
                raise ValueError("outer artifact scope cap")
            rows[rel] = {"bytes": size, "sha256": digest(p)}
    return {"schema": "ndu.synthetic.outer-file-manifest.v1",
            "total_bytes": total, "files": rows}
