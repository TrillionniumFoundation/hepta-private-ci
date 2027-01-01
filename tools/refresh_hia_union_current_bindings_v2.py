#!/usr/bin/env python3
"""Refresh existing current identities and eight inverse patches in a dependency DAG."""
import argparse
import copy
import difflib
from graphlib import TopologicalSorter
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

NAMES = ("example_validation", "model_metadata_lookup", "timestamp_validation",
         "timestamp_deadline", "timestamp_arithmetic", "timestamp_epoch",
         "timestamp_format", "timestamp_calendar")
KEYS = ("qualification_sources", "qualification_inputs", "current_sources")
PYTHON_CONTRACT = "hia/external_system_manifest_encoding.buffer_contract.json"
PYTHON_SCHEMA = "codex.hia.external-system-manifest-encoding.buffer-contract.v1"
FIELDS = ("bytes", "sha256", "git_blob")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def record(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()

def noncurrent(value):
    value = copy.deepcopy(value)
    for key in KEYS:
        rows = value.get(key, [])
        if isinstance(rows, dict):
            value[key] = {path: None for path in rows}
        else:
            for row in rows:
                for field in FIELDS:
                    row.pop(field, None)
    return value

def check_python_originals(path, doc, read):
    """Admit the one current_sources inventory without rebinding its originals."""
    if "current_sources" not in doc:
        return
    assert path == PYTHON_CONTRACT and doc.get("schema") == PYTHON_SCHEMA, (
        path, "unsupported current_sources contract")
    assert doc.get("module") == "external_system_manifest_encoding"
    assert isinstance(doc["current_sources"], list)
    expected = doc["qualification"]["python_import_closure"]["current_source_descriptors"]
    assert type(expected) is int and expected == 54
    assert len(doc["current_sources"]) == expected
    reference = doc["semantic_reference"]
    tests = doc["preserved_original_tests"]
    assert reference["frozen_fixture"] == (
        "hia/fixtures/external_system_manifest_encoding/proposal_original.py")
    assert tests["path"] == (
        "tools/hepta-engineering-control/test_assimilation_contracts.py")
    assert tests["whole_file_unchanged"] is True
    assert type(tests["methods"]) is int and tests["methods"] == 2
    assert type(tests["skips_permitted"]) is int and tests["skips_permitted"] == 0
    for source_path, expected in (
        (reference["frozen_fixture"], reference), (tests["path"], tests)
    ):
        assert type(expected["bytes"]) is int and expected["bytes"] >= 0
        assert record(read(source_path)) == {
            field: expected[field] for field in FIELDS
        }, (source_path, "frozen Python original differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expect-module-count", type=int, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = args.repo.resolve(strict=True)
    out = args.output_dir.resolve()
    assert not out.is_relative_to(root), "evidence must be outside the checkout"
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root / "hia/tests"))
    admission = importlib.import_module("refresh_qualification_contracts")
    observed = {}
    def physical(path):
        return admission.read_source(root, path, observed)
    lock = json.loads(physical("hia/toolchain.json"))
    assert len(lock["modules"]) == len(set(lock["modules"])) == args.expect_module_count
    rev = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    source_head = rev.stdout.strip() if rev.returncode == 0 else None
    contracts, old_bytes, graph = {}, {}, {}
    for file in sorted((root / "hia").glob("*.buffer_contract.json")):
        path = file.relative_to(root).as_posix()
        raw = physical(path)
        doc = json.loads(raw)
        check_python_originals(path, doc, physical)
        if not any(key in doc for key in KEYS):
            continue
        inputs = []
        for key in KEYS:
            if key not in doc:
                continue
            if isinstance(doc[key], dict):
                assert path == "hia/operations_terminal_transition.buffer_contract.json" and key == "qualification_inputs"
                assert all(isinstance(p, str) and isinstance(v, str) and len(v) == 64
                           and all(c in "0123456789abcdef" for c in v)
                           for p, v in doc[key].items())
                inputs.extend(doc[key])
                continue
            assert isinstance(doc[key], list), (path, key)
            names = []
            for row in doc[key]:
                assert isinstance(row, dict) and {"path", "bytes", "sha256"} <= set(row), (path, key)
                assert isinstance(row["path"], str)
                assert type(row["bytes"]) is int and row["bytes"] >= 0
                assert isinstance(row["sha256"], str) and len(row["sha256"]) == 64
                if "git_blob" in row:
                    assert isinstance(row["git_blob"], str) and len(row["git_blob"]) == 40
                names.append(row["path"])
                inputs.append(row["path"])
            assert len(names) == len(set(names)), (path, key, "duplicate current rows")
        contracts[path], old_bytes[path], graph[path] = doc, raw, set(inputs)
    projectors = {}
    for name in NAMES:
        sources = importlib.import_module(name + "_oracle" if name == "example_validation" else name + "_sources")
        common = importlib.import_module(name + "_common")
        report = {"inputs": {}}
        frozen = sources.originals(report)
        path = (sources.FIXTURE / "default_projection.json").relative_to(root).as_posix()
        if (root / path).exists():
            raw = physical(path)
            doc = json.loads(raw)
            assert doc["reference_manifest_sha256"] == sources.ORIGINAL_MANIFEST_SHA256
        else:
            assert name == "example_validation", path
            raw = None
            doc = {"schema": "codex.hia.example-validation-workspace-projection.v1",
                   "reference_manifest_sha256": sources.ORIGINAL_MANIFEST_SHA256,
                   "files": {"codex-rs/Cargo.lock": {}, "codex-rs/Cargo.toml": {}}}
        expected = ({"codex-rs/Cargo.lock", "codex-rs/Cargo.toml"}
                    if name == "example_validation" else sources.PROJECTED_PATHS)
        assert set(doc["files"]) == set(expected), name
        for item, row in doc["files"].items():
            if row:
                assert row["original_sha256"] == sha(frozen[item]), (name, item)
        old_bytes[path], graph[path] = raw, set(doc["files"])
        projectors[path] = (name, sources, common, frozen, doc, report)
    nodes = set(graph)
    dependencies = {path: graph[path] & nodes for path in graph}
    order = list(TopologicalSorter(dependencies).static_order())
    assert len(order) == len(nodes)
    for inputs in graph.values():
        for path in inputs - nodes:
            physical(path)
    planned, changed_rows, noncurrent_checks, inverses = {}, [], [], {}
    def current(path):
        if path in planned:
            return planned[path]
        assert path not in nodes, ("derived input not ready", path)
        return physical(path)
    for path in order:
        if path in contracts:
            old = contracts[path]
            doc = copy.deepcopy(old)
            for key in KEYS:
                rows = doc.get(key, [])
                if isinstance(rows, dict):
                    for input_path, before in rows.items():
                        after = sha(current(input_path))
                        if before != after:
                            changed_rows.append({"contract": path, "inventory": key,
                                                 "source_path": input_path, "field": "sha256",
                                                 "before": before, "after": after})
                            doc[key][input_path] = after
                    continue
                for index, row in enumerate(rows):
                    actual = record(current(row["path"]))
                    for field in FIELDS:
                        if field in row and row[field] != actual[field]:
                            changed_rows.append({"contract": path, "inventory": key, "row": index,
                                                 "source_path": row["path"], "field": field,
                                                 "before": row[field], "after": actual[field]})
                            row[field] = actual[field]
            assert noncurrent(old) == noncurrent(doc), path
            noncurrent_checks.append({"path": path, "equal": True,
                                      "normalized_sha256": sha(encode(noncurrent(doc)))})
            planned[path] = encode(doc)
        else:
            name, sources, common, frozen, old, report = projectors[path]
            doc = copy.deepcopy(old)
            for input_path in doc["files"]:
                raw, original = current(input_path), frozen[input_path]
                key = (sha(raw), sha(original))
                if key not in inverses:
                    lines = raw.decode().splitlines(keepends=True)
                    expected = original.decode().splitlines(keepends=True)
                    changes = []
                    for tag, start, end, first, last in difflib.SequenceMatcher(
                            a=lines, b=expected, autojunk=False).get_opcodes():
                        if tag != "equal":
                            changes.append({"current_start": start, "current_end": end,
                                            "current_lines": lines[start:end],
                                            "original_lines": expected[first:last]})
                    restored, last_start = list(lines), len(lines) + 1
                    for change in reversed(changes):
                        start, end = change["current_start"], change["current_end"]
                        assert 0 <= start <= end <= len(restored) and end < last_start
                        assert restored[start:end] == change["current_lines"]
                        restored[start:end] = change["original_lines"]
                        last_start = start
                    assert "".join(restored).encode() == original
                    inverses[key] = {"original_sha256": sha(original), "current_sha256": sha(raw),
                                     "changes": changes}
                doc["files"][input_path] = inverses[key]
            planned[path] = encode(doc)
    changed = [path for path in order if old_bytes[path] != planned[path]]
    admission.unchanged(observed)
    for name, sources, common, frozen, doc, report in projectors.values():
        common.recheck(report)
    prepared = []
    if args.write:
        try:
            for path in changed:
                target, prior = root / path, old_bytes[path]
                if prior is not None:
                    backup = out / "preimages" / path
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    if backup.exists():
                        assert backup.read_bytes() == prior, ("prior evidence exists", path)
                    else:
                        backup.write_bytes(prior)
                descriptor, name = tempfile.mkstemp(prefix=target.name + ".", dir=target.parent)
                temporary = Path(name)
                prepared.append((temporary, target))
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(planned[path])
                    stream.flush()
                    os.fsync(stream.fileno())
                bits = stat.S_IMODE(target.stat().st_mode) if target.exists() else 0o644
                temporary.chmod(bits)
            admission.unchanged(observed)
            for temporary, target in prepared:
                os.replace(temporary, target)
        finally:
            for temporary, target in prepared:
                temporary.unlink(missing_ok=True)
    validations = []
    if args.write or not changed:
        post_observed = {}
        for path, original in contracts.items():
            doc = json.loads(admission.read_source(root, path, post_observed))
            assert noncurrent(original) == noncurrent(doc), path
            for key in KEYS:
                rows = doc.get(key, [])
                if isinstance(rows, dict):
                    for input_path, expected in rows.items():
                        assert sha(admission.read_source(root, input_path, post_observed)) == expected
                    continue
                for row in rows:
                    actual = record(admission.read_source(root, row["path"], post_observed))
                    assert all(row[field] == actual[field] for field in FIELDS if field in row), (path, row["path"])
        admission.unchanged(post_observed)
        for path, (name, sources, common, frozen, doc, pre_report) in projectors.items():
            report = {"inputs": {}}
            same_frozen = sources.originals(report)
            assert same_frozen == frozen
            sources.default_projection(report, same_frozen)
            common.recheck(report)
            validations.append({"module": name, "status": "passed", "frozen_files": len(frozen)})
            (out / (name + "-original-projection.json")).write_bytes(encode(report))
        original_four = admission.refresh(root, write=False)
        assert not original_four["changed_contracts"], original_four
    else:
        original_four = None
    static = {p: item for p, item in observed.items()
              if p.relative_to(root).as_posix() not in changed}
    admission.unchanged(static)
    result = {
        "schema": "hia.union.current-bindings-dag-refresh.v1",
        "source_head": source_head, "source_head_does_not_claim_worktree_clean": True,
        "module_count": len(lock["modules"]), "write": args.write,
        "derived_node_order": order,
        "derived_dependencies": {p: sorted(d) for p, d in dependencies.items() if d},
        "changed_paths": changed, "changed_current_fields": changed_rows,
        "non_current_field_checks": noncurrent_checks, "frozen_originals_unchanged": True,
        "original_projection_validations": validations,
        "original_four_contract_check": original_four,
        "files": [{"path": p, "before": record(old_bytes[p]) if old_bytes[p] is not None else None,
                   "after": record(planned[p])} for p in changed],
        "native_qualification_executed": False,
    }
    (out / "current-bindings-dag-refresh.json").write_bytes(encode(result))
    print(json.dumps({
        "report": str(out / "current-bindings-dag-refresh.json"),
        "module_count": result["module_count"], "contract_count": len(contracts),
        "changed_paths": len(changed), "changed_current_fields": len(changed_rows),
        "original_projection_checks": validations,
        "original_four_contract_check": original_four,
        "native_qualification_executed": False,
    }), flush=True)
    return 0 if args.write or not changed else 1

if __name__ == "__main__":
    raise SystemExit(main())
