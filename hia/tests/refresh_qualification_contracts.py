#!/usr/bin/env python3
"""Refresh reviewed qualification bindings after an explicit toolchain upgrade.

The source contract, original authority and validation obligations stay unchanged.
Run the original component, ABI and consumer gates for the resulting candidate.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile

from toolchain_identity import compiler_identity

ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "memory_engram_confidence",
    "memory_engram_resource_budget",
    "memory_engram_sparse_select",
    "prompt_portfolio_step",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    value = path.lstat()
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read_source(root, relative, observed):
    require(isinstance(relative, str), "source path must be text")
    name = PurePosixPath(relative)
    require(not name.is_absolute() and str(name) == relative
            and relative not in ("", ".")
            and not any(part in (".", "..", ".git") for part in name.parts),
            "source path must remain inside the repository")
    path = root / relative
    require(path.resolve(strict=True) == path, "source path must be physical")
    before = identity(path)
    require(stat.S_ISREG(before[2]), "source must be a regular file")
    raw = path.read_bytes()
    require(identity(path) == before, "source changed while reading: " + relative)
    item = (before, raw)
    require(path not in observed or observed[path] == item,
            "source changed during refresh: " + relative)
    observed[path] = item
    return raw


def unchanged(observed):
    for path, (expected, raw) in observed.items():
        require(identity(path) == expected and path.read_bytes() == raw
                and identity(path) == expected,
                "input changed before publication: " + str(path))


def prepare(root, modules):
    root = Path(root).resolve(strict=True)
    require(modules and len(modules) == len(set(modules))
            and all(module in MODULES for module in modules),
            "select distinct registered qualification contracts")
    observed = {}
    lock = json.loads(read_source(root, "hia/toolchain.json", observed))
    revision, bootstrap = compiler_identity(lock)
    require(lock.get("target") == "x86_64-unknown-linux-gnu",
            "qualification contracts require the existing native target")
    plans = []
    for module in modules:
        require(module in lock.get("modules", []), "module absent from current lock")
        relative = "hia/" + module + ".buffer_contract.json"
        original = read_source(root, relative, observed)
        contract = json.loads(original)
        require(contract.get("schema") ==
                "codex.hia." + module.replace("_", "-") + "-buffer-contract.v1",
                "unknown qualification contract schema")
        require(contract.get("abi") == "borrowed-buffers-u32-v1"
                and contract.get("symbol") == "codex_hia_" + module,
                "qualification ABI identity differs")
        validation = contract.get("validation", {})
        gate = "hia/tests/test_" + module + "_abi.py"
        require(validation.get("source_state") == "SOURCE_ONLY"
                and validation.get("historical_qualification_transferred") is False
                and validation.get("raw_gate") == gate,
                "refresh requires source obligations without transferred success")
        source_path = "hia/" + module + ".hepta"
        source = read_source(root, source_path, observed)
        require(contract.get("source_bytes") == len(source)
                and contract.get("source_sha256") == digest(source),
                "HIA source changed; review its ABI contract before rebinding")
        rows = contract.get("qualification_sources")
        require(isinstance(rows, list) and rows
                and all(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                        and type(row["bytes"]) is int and row["bytes"] >= 0
                        and isinstance(row["sha256"], str) and len(row["sha256"]) == 64
                        and all(value in "0123456789abcdef" for value in row["sha256"])
                        and ("git_blob" not in row or (isinstance(row["git_blob"], str)
                             and len(row["git_blob"]) == 40
                             and all(value in "0123456789abcdef" for value in row["git_blob"])))
                        for row in rows),
                "qualification inventory fields differ")
        paths = [row["path"] for row in rows]
        require(all(isinstance(path, str) for path in paths)
                and len(paths) == len(set(paths))
                and {source_path, gate, "hia/toolchain.json"}.issubset(paths),
                "qualification inventory is incomplete or duplicated")
        current = []
        for row in rows:
            path = row["path"]
            raw = read_source(root, path, observed)
            refreshed = {"path": path, "bytes": len(raw), "sha256": digest(raw)}
            if "git_blob" in row:
                refreshed["git_blob"] = hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            current.append(refreshed)
        candidate = dict(contract)
        candidate["hepta_revision"] = revision
        candidate["qualification_sources"] = current
        raw = (json.dumps(candidate, indent=2) + "\n").encode()
        plans.append((root / relative, original, raw))
    unchanged(observed)
    return plans, observed, revision, bootstrap


def refresh(root, modules=MODULES, *, write=False):
    plans, observed, revision, bootstrap = prepare(root, modules)
    changed = [item for item in plans if item[1] != item[2]]
    pending = []
    try:
        if write:
            for path, _, raw in changed:
                descriptor, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
                temporary = Path(name)
                pending.append((temporary, path))
                with os.fdopen(descriptor, "wb") as output:
                    output.write(raw)
                    output.flush()
                    os.fsync(output.fileno())
                os.chmod(temporary, stat.S_IMODE(observed[path][0][2]))
            unchanged(observed)
            for temporary, path in pending:
                os.replace(temporary, path)
    finally:
        for temporary, _ in pending:
            temporary.unlink(missing_ok=True)
    return {
        "revision": revision,
        "bootstrap_sha256": bootstrap,
        "checked_contracts": list(modules),
        "changed_contracts": [path.name for path, _, _ in changed],
        "written_contracts": [path.name for path, _, _ in changed] if write else [],
        "qualification_executed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", action="append", choices=MODULES)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true",
                      help="Replace only compiler and existing source binding fields.")
    mode.add_argument("--check", action="store_true",
                      help="Check bindings without modifying files (the default).")
    args = parser.parse_args()
    result = refresh(ROOT, tuple(args.module) if args.module else MODULES, write=args.write)
    print(json.dumps(result, sort_keys=True))
    return 0 if args.write or not result["changed_contracts"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
