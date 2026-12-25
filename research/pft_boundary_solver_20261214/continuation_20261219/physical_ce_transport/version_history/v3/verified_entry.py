"""Execute frozen scientific bytes after verifying every scientific source."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import types

SCIENCE_FREEZE = "2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4"
SOURCE_NAMES = {"PROTOCOL.json", "build_colab_task.py", "coordinator.py",
                "owner_worker.py", "prepare_problem.py", "wire.py"}


def read_regular(path, limit):
    path = Path(path)
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("source_path_not_absolute_regular")
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("source_file_extent")
    raw = path.read_bytes()
    if len(raw) > limit:
        raise ValueError("source_file_extent")
    return raw


def verified_parts(root, expected):
    if expected != SCIENCE_FREEZE:
        raise ValueError("unregistered_scientific_freeze")
    raw = read_regular(root / "SOURCE_FREEZE.json", 16384)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("scientific_manifest_changed")
    manifest = json.loads(raw)
    if (manifest.get("schema") != "pft.physical-ce.source-freeze.v1"
            or set(manifest.get("files", {})) != SOURCE_NAMES):
        raise ValueError("scientific_manifest_schema")
    parts = {}
    for name, target in manifest["files"].items():
        value = read_regular(root / name, 262144)
        if hashlib.sha256(value).hexdigest() != target:
            raise ValueError("scientific_source_changed")
        parts[name] = value
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--script", choices=("prepare_problem.py", "owner_worker.py",
                                            "coordinator.py", "build_colab_task.py"), required=True)
    parser.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    root = Path(args.source_root)
    parts = verified_parts(root, args.source_freeze_sha256)
    # No scientific module is imported from a path or a .pyc file. NumPy remains
    # the existing installed dependency, whose observed version is in responses.
    module = types.ModuleType("wire")
    module.__file__ = str(root / "wire.py")
    sys.modules["wire"] = module
    exec(compile(parts["wire.py"], module.__file__, "exec"), module.__dict__)
    script = str(root / args.script)
    tail = args.args[1:] if args.args[:1] == ["--"] else args.args
    sys.argv = [script, *tail]
    namespace = {"__name__": "__main__", "__file__": script, "__package__": None}
    exec(compile(parts[args.script], script, "exec"), namespace)
    verified_parts(root, args.source_freeze_sha256)


if __name__ == "__main__":
    main()
