"""Immutable source, file inventory and original receipt primitives."""

import hashlib
import importlib.util
import json
from pathlib import Path


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            state.update(block)
    return state.hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def verify_source(root, name, expected=None):
    root = Path(root)
    digest = sha(root / name)
    require(expected is None or digest == expected, "Source manifest differs: " + str(root))
    declared = read(root / name)["files"]
    paths = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths)
            and {p.relative_to(root).as_posix() for p in paths if p.is_file()} == set(declared) | {name},
            "Extra, missing or aliased source members")
    for member, wanted in declared.items():
        require(sha(root / member) == wanted, "Source member changed: " + member)
    return digest


def module_from(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inventory(root):
    files = {}
    for path in sorted(Path(root).rglob("*")):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "Aliased original output")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(Path(root) / "ALL_FILES.json", {"files": files, "file_count": len(files),
          "bytes_excluding_inventory": sum(x["bytes"] for x in files.values())})


def verify_inventory(root):
    declared = read(root / "ALL_FILES.json")["files"]
    files = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in files)
            and {p.relative_to(root).as_posix() for p in files if p.is_file()} == set(declared) | {"ALL_FILES.json"},
            "Original evidence population changed")
    for name, row in declared.items():
        path = root / name
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Changed evidence: " + name)
    return sha(root / "ALL_FILES.json")
