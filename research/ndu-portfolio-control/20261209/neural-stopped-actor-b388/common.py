"""Exclusive durable artifacts and exact source/input identities."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def write(path, value):
    path = Path(path)
    with path.open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def verify_source(root, manifest="SOURCE_MANIFEST.json", expected=None):
    root = Path(root)
    digest = sha(root / manifest)
    require(expected is None or digest == expected, "Source manifest changed")
    files = read(root / manifest)["files"]
    physical = list(root.rglob("*"))
    require(not any(path.is_symlink() for path in physical)
            and {path.relative_to(root).as_posix() for path in physical if path.is_file()} == set(files) | {manifest},
            "Unexpected, missing or aliased source member")
    for name, expected_digest in files.items():
        require(sha(root / name) == expected_digest, "Changed source member: " + name)
    return digest


def inventory(root):
    root = Path(root)
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and (path.is_file() or path.is_dir()), "Aliased evidence object")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(root / "ALL_FILES.json", {"files": files, "file_count": len(files),
          "bytes_excluding_this_inventory": sum(value["bytes"] for value in files.values())})


def verify_inventory(root):
    root = Path(root)
    declared = read(root / "ALL_FILES.json")["files"]
    paths = list(root.rglob("*"))
    require(not any(path.is_symlink() for path in paths)
            and {path.relative_to(root).as_posix() for path in paths if path.is_file()} == set(declared) | {"ALL_FILES.json"},
            "Original complete evidence population differs")
    for name, value in declared.items():
        require((root / name).stat().st_size == value["bytes"] and sha(root / name) == value["sha256"],
                "Retained original evidence changed: " + name)
    return sha(root / "ALL_FILES.json")


def module_from(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def disjoint_output(output, immutable):
    output = Path(output).resolve()
    for path in immutable:
        path = Path(path).resolve()
        require(not output.is_relative_to(path) and not path.is_relative_to(output),
                "New output overlaps an immutable input, source or previous result")
