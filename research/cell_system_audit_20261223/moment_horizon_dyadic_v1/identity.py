"""Small immutable-file gates shared by build and qualification drivers."""

from hashlib import sha256
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def read_pinned(root, name, expected):
    root = Path(root).resolve()
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts, "relative pinned file")
    path = root / relative
    require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
            "ordinary pinned file inside root: " + name)
    data = path.read_bytes()
    require(digest(data) == expected, "pinned file changed: " + name)
    return data


def snapshot(root, pins):
    return {name: {"sha256": expected, "bytes": len(read_pinned(root, name, expected))}
            for name, expected in sorted(pins.items())}


def source_snapshot(here, expected_manifest):
    raw = (here / "SOURCE_MANIFEST_V1.json").read_bytes()
    require(digest(raw) == expected_manifest, "frozen source manifest differs")
    manifest = json.loads(raw)
    return snapshot(here, {item["path"]: item["sha256"] for item in manifest["files"]})


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def file_record(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "ordinary artifact required")
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}
