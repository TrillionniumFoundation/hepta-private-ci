#!/usr/bin/env python3
"""Run every original caller boundary against one immutable Git snapshot.

This diagnostic reads tracked Git blobs without changing the checkout, index,
refs, or target directory. It is not the normal filesystem CI proof receipt.
No product boundary, source pattern, or expected caller set is changed. Use the
ordinary verifier and independent QA suite on the final candidate as well.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.abc
import importlib.util
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path


class Snapshot:
    def __init__(self, repository: Path, revision: str):
        self.repository = repository
        self.env = {
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_LAZY_FETCH": "1",
        }
        self.revision = self.git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
        self.entries: dict[str, tuple[str, str]] = {}
        self.blobs: dict[str, bytes] = {}
        for row in self.git("ls-tree", "-rz", self.revision).split(b"\0"):
            if not row:
                continue
            meta, name = row.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            if kind == "blob":
                self.entries[name.decode()] = mode, oid

    def git(self, *args: str) -> bytes:
        return subprocess.check_output(
            ["git", *args], cwd=self.repository, env=self.env
        )

    def read_batch(self, paths: list[str]) -> None:
        oids = list(dict.fromkeys(self.entries[path][1] for path in paths))
        missing = [oid for oid in oids if oid not in self.blobs]
        if not missing:
            return
        result = subprocess.run(
            ["git", "cat-file", "--batch"],
            input=("\n".join(missing) + "\n").encode(),
            cwd=self.repository,
            env=self.env,
            stdout=subprocess.PIPE,
            check=True,
        ).stdout
        cursor = 0
        for expected in missing:
            end = result.index(b"\n", cursor)
            header = result[cursor:end].split()
            if len(header) != 3 or header[0].decode() != expected or header[1] != b"blob":
                raise RuntimeError(f"missing or invalid snapshot blob: {expected}")
            length = int(header[2])
            cursor = end + 1
            body = result[cursor : cursor + length]
            actual = hashlib.sha1(b"blob " + str(length).encode() + b"\0" + body).hexdigest()
            if actual != expected or result[cursor + length : cursor + length + 1] != b"\n":
                raise RuntimeError(f"snapshot blob identity mismatch: {expected}")
            self.blobs[expected] = body
            cursor += length + 1
        if cursor != len(result):
            raise RuntimeError("unexpected trailing Git batch data")

    def read(self, path: str) -> bytes:
        mode, oid = self.entries[path]
        if mode not in {"100644", "100755"}:
            raise RuntimeError(f"snapshot source is not a regular file: {path}")
        self.read_batch([path])
        return self.blobs[oid]


class SnapshotPath:
    """Read-only path surface required by the original boundary functions."""

    def __init__(self, snapshot: Snapshot, relative: str = ""):
        self.snapshot = snapshot
        self.relative = relative

    def __truediv__(self, other: object) -> SnapshotPath:
        relative = posixpath.normpath(posixpath.join(self.relative, str(other)))
        if relative.startswith("/") or relative == ".." or relative.startswith("../"):
            raise ValueError("snapshot path escapes the repository")
        return SnapshotPath(self.snapshot, relative)

    def is_file(self) -> bool:
        row = self.snapshot.entries.get(self.relative)
        return row is not None and row[0] in {"100644", "100755"}

    def read_text(self, encoding: str = "utf-8") -> str:
        return self.snapshot.read(self.relative).decode(encoding)


class SnapshotImports(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot

    def find_spec(self, fullname: str, path=None, target=None):
        if fullname.startswith("hepta_") and f"scripts/{fullname}.py" in self.snapshot.entries:
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        relative = f"scripts/{module.__name__}.py"
        module.__file__ = str(self.snapshot.repository / relative)
        source = self.snapshot.read(relative)
        exec(compile(source, module.__file__, "exec"), module.__dict__)


def emit(value: object) -> None:
    print(json.dumps(value, sort_keys=True), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--lexical-only", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    snapshot = Snapshot(args.repository, args.revision)
    root = SnapshotPath(snapshot)
    sys.meta_path.insert(0, SnapshotImports(snapshot))
    module_name = "snapshot_original_callers_verifier"
    spec = importlib.util.spec_from_loader(module_name, loader=None)
    verifier = importlib.util.module_from_spec(spec)
    verifier.__file__ = str(snapshot.repository / "scripts/verify_hepta_callers.py")
    sys.modules[module_name] = verifier
    source = snapshot.read("scripts/verify_hepta_callers.py")
    exec(compile(source, verifier.__file__, "exec"), verifier.__dict__)
    data = verifier._load_manifest(root / "CALLERS.toml")
    boundaries = verifier._boundary_rows(data)
    ignored = verifier._string_tuple(data, "ignored_path_fragments")
    prefixes = tuple(name.rstrip("/") + "/" for name in verifier._string_tuple(data, "source_roots"))
    paths = sorted(path for path in snapshot.entries if path.endswith(".rs") and path.startswith(prefixes))
    snapshot.read_batch(paths)
    raw = {path: snapshot.read(path).decode("utf-8") for path in paths}
    code = {
        path: verifier._strip_cfg_test_items(verifier._strip_rust_non_code(body))
        for path, body in raw.items()
    }
    emit({"phase": "snapshot", "revision": snapshot.revision, "tracked_rust": len(paths), "immutable_blobs_verified": True})
    fields = {}
    calls = verifier.CallIndexes()
    passed = []
    failures = []
    skipped = []
    # Print the inexpensive lexical results first, without changing any check.
    ordered = sorted(boundaries, key=lambda boundary: bool(boundary.receiver_type))
    for boundary in ordered:
        if args.lexical_only and boundary.receiver_type:
            skipped.append(boundary.identifier)
            continue
        emit({"phase": "boundary_start", "boundary": boundary.identifier})
        try:
            verifier._verify_boundary(root, boundary, code, ignored, raw_source_index=raw, field_indexes=fields, call_indexes=calls)
            passed.append(boundary.identifier)
        except Exception as error:
            failure = {"boundary": boundary.identifier, "error": str(error)}
            failures.append(failure)
            emit({"phase": "boundary_failure", **failure})
    checks = {}
    for name, callback in [
        ("privileged_inventory", lambda: verifier._verify_privileged_inventory(data, boundaries)),
        ("protected_files", lambda: verifier._verify_protected_files(root, data)),
    ]:
        try:
            checks[name] = {"status": "PASS", "items": callback()}
        except Exception as error:
            checks[name] = {"status": "FAIL", "error": str(error)}
    inventory = json.loads((root / "qa/b4-no-bypass/KERNEL_AUTHORITY_BOUNDARIES.json").read_text())
    differences = []
    for row in inventory["boundaries"]:
        patterns = [re.compile(pattern) for pattern in row["callPatterns"]]
        observed = {
            path for path, body in raw.items()
            if path != row["definitionPath"]
            and not verifier._is_ignored(path, ignored)
            and row["typeMarker"] in body
            and any(pattern.search(code[path]) for pattern in patterns)
        }
        expected = set(row["allowedCallers"])
        if observed != expected:
            differences.append({"boundary": row["id"], "missing": sorted(expected - observed), "unexpected": sorted(observed - expected)})
    emit({
        "phase": "complete",
        "revision": snapshot.revision,
        "tracked_rust": len(paths),
        "boundaries": len(boundaries),
        "passed_boundaries": passed,
        "failures": failures,
        "skipped_typed_boundaries": skipped,
        "other_checks": checks,
        "independent_boundaries": len(inventory["boundaries"]),
        "independent_differences": differences,
        "normal_ci_proof_receipt": False,
    })
    return 1 if failures or differences or any(item["status"] != "PASS" for item in checks.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
