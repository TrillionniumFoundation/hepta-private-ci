"""Byte-only freeze; imports only stdlib, never the comparator or Owner."""
import argparse
import ctypes
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import signal
import subprocess
import sys
import sysconfig
import time
import traceback

HERE = Path(__file__).resolve().parent
OWN = ("freeze_identity.py", "run_once.py", "PROTOCOL_ZH.md", "OWNER_BINDING.json")
SCIENCE = ("compare_saved.py", "PROTOCOL_ZH.md", "INPUT_BINDINGS.json")


def require(ok, text):
    if not ok:
        raise ValueError(text)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular file: " + str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def members(root, names):
    require({p.name for p in root.iterdir()} == set(names), "Exact source directory")
    return {n: identity(root / n) for n in names}


def fixed_inputs(args, pins):
    observed = {}
    for key, root in (("parent_source", args.parent_source), ("run", args.saved_run),
                      ("execution", args.saved_execution)):
        for name, expected in pins[key].items():
            observed[key + "/" + name] = identity(root / name)
            require(observed[key + "/" + name] == expected, "Input: " + name)
    manifest = read(args.saved_run / "MANIFEST.json")
    actual = {str(p.relative_to(args.saved_run)) for p in args.saved_run.rglob("*") if p.is_file()}
    require(actual == set(manifest) | {"MANIFEST.json"}, "Closed original run")
    for name, expected in manifest.items():
        observed["run/" + name] = identity(args.saved_run / name)
        require(observed["run/" + name] == expected, "Original member: " + name)
    return observed


def runtime(parent):
    old = parent["runtime"]
    executable = Path(sys.executable).resolve()
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16)
            and sys.version == old["python"]["version"], "Fixed CPython version")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and not sys.flags.optimize, "Fixed -I -S -B flags")
    require(str(executable) == old["python"]["resolved"]
            and identity(executable) == {k: old["python"][k] for k in ("bytes", "sha256")}, "Interpreter bytes")
    base = Path(sysconfig.get_path("stdlib")).resolve()
    require(str(base) == old["stdlib_root"], "Stdlib root")
    files = dict(old["stdlib_files"])
    for name, value in list(sys.modules.items()):
        if name == "__main__" or value is None or not getattr(value, "__file__", None):
            continue
        path = Path(value.__file__).resolve()
        require(path.is_relative_to(base), "No nonstdlib import: " + name)
        files[str(path.relative_to(base))] = identity(path)
    for name, expected in old["stdlib_files"].items():
        require(identity(base / name) == expected, "Original stdlib changed")
    return {"python": dict(old["python"]), "stdlib_root": str(base), "stdlib_files": files,
            "flags": ["-I", "-S", "-B"], "nonstdlib_modules": [],
            "scope": "Original 60 files plus observed stdlib closure; no complete OS/shared-library claim."}


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "parent-source", "saved-run", "saved-execution", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name in vars(args):
        setattr(args, name, getattr(args, name).resolve())
    for root in (HERE, args.source, args.parent_source, args.saved_run, args.saved_execution):
        require(not args.output.is_relative_to(root) and not root.is_relative_to(args.output), "Fresh evidence path")
    args.output.mkdir(exist_ok=False)
    record = {"schema": "hepta.mlmc-saved-cost.identity-preparation.v1", "passed": False,
              "comparator_imported": False, "owner_imported": False, "aggregation_executed": False}
    try:
        own, science = members(HERE, OWN), members(args.source, SCIENCE)
        pins, binding = read(args.source / "INPUT_BINDINGS.json"), read(HERE / "OWNER_BINDING.json")
        owner = (HERE / binding["relative_path"]).resolve()
        require(identity(owner) == {k: binding[k] for k in ("bytes", "sha256")}, "Fixed unchanged Owner")
        before = fixed_inputs(args, pins)
        runtime_before = runtime(read(args.parent_source / "SOURCE_FREEZE.json"))
        sf = {"schema": "hepta.mlmc-saved-cost.freeze.v1", "sources": science}
        write(args.source / "SOURCE_FREEZE.json", sf)
        ef = {"schema": "hepta.mlmc-saved-cost.execution-freeze.v1", "sources": own,
              "scientific_freeze": identity(args.source / "SOURCE_FREEZE.json"), "owner": identity(owner),
              "runtime": runtime_before, "child_wait_seconds": 60, "cleanup_wait_seconds": 5}
        write(HERE / "SOURCE_FREEZE.json", ef)
        require(members(HERE, (*OWN, "SOURCE_FREEZE.json")) == dict(own, **{"SOURCE_FREEZE.json": identity(HERE / "SOURCE_FREEZE.json")})
                and members(args.source, (*SCIENCE, "SOURCE_FREEZE.json"))
                == dict(science, **{"SOURCE_FREEZE.json": identity(args.source / "SOURCE_FREEZE.json")}), "Sources unchanged")
        after = fixed_inputs(args, pins)
        require(before == after and runtime(read(args.parent_source / "SOURCE_FREEZE.json")) == runtime_before,
                "Inputs/runtime unchanged")
        record.update(passed=True, identity_before=before, identity_after=after, sources=science, execution=own,
                      scientific_freeze=identity(args.source / "SOURCE_FREEZE.json"),
                      execution_freeze=identity(HERE / "SOURCE_FREEZE.json"), runtime_files=len(runtime_before["stdlib_files"]))
    except BaseException:
        record["error"] = traceback.format_exc()
    write(args.output / "RESULT.json", record)
    write(args.output / "MANIFEST.json", {"RESULT.json": identity(args.output / "RESULT.json")})
    print(json.dumps({"passed": record["passed"], "aggregation_executed": False}))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
