#!/usr/bin/env python3
"""Read-only path, blob, and registered-module inventory at an explicit commit."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args])


def inventory(repo: Path, revision: str, heads_file: Path | None) -> dict:
    commit = git(repo, "rev-parse", f"{revision}^{{commit}}").decode().strip()
    raw = git(repo, "ls-tree", "-r", "-z", commit)
    entries = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        identity, name = record.split(b"\t", 1)
        mode, kind, blob = identity.decode().split()
        entries.append((name.decode("utf-8"), mode, kind, blob))
    paths = {entry[0] for entry in entries}
    directories = {str(parent) for name in paths for parent in PurePosixPath(name).parents}

    def exists(path: str) -> bool:
        return path in paths or path in directories

    registry_paths = [
        "docs/modules/MODULES.json",
        "docs/modules/CARGO_BINDINGS.json",
        "docs/modules/SOURCE_BINDINGS.json",
    ]
    registry_bytes = {name: git(repo, "show", f"{commit}:{name}") for name in registry_paths}
    modules = json.loads(registry_bytes[registry_paths[0]])["modules"]
    cargo = json.loads(registry_bytes[registry_paths[1]])["bindings"]
    source = json.loads(registry_bytes[registry_paths[2]])["bindings"]
    source_by_module = {binding["module"]: binding for binding in source}
    module_ids = {module["id"] for module in modules}
    module_rows = []
    for module in modules:
        roots = [binding["path"] for binding in module["rootBindings"]]
        evidence = source_by_module[module["id"]]["sourceEvidenceRoots"]
        module_rows.append({
            "module": module["id"],
            "declared_roots": roots,
            "missing_declared_roots": [root for root in roots if not exists(root)],
            "missing_evidence_paths": [root for root in evidence if not exists(root)],
            "technical_document_present": module["technicalDocument"] in paths,
            "unknown_dependency_ids": [name for name in module["uses"] if name not in module_ids],
        })
    by_blob = defaultdict(list)
    for name, _, kind, blob in entries:
        if kind == "blob":
            by_blob[blob].append(name)
    duplicate_groups = [names for names in by_blob.values() if len(names) > 1]
    report = {
        "schema": "hepta.cell-system.structural-audit.v1",
        "commit": commit,
        "scope": "All tracked path and blob identities and all registered module paths; not semantic review of every file or branch history.",
        "tree_stream_sha256": hashlib.sha256(raw).hexdigest(),
        "tracked_entries": len(entries),
        "entry_types": dict(sorted(Counter(entry[2] for entry in entries).items())),
        "top_level": dict(sorted(Counter(name.split('/')[0] for name in paths).items())),
        "extensions": dict(sorted(Counter(PurePosixPath(name).suffix or '(none)' for name in paths).items())),
        "exact_duplicate_blob_groups": len(duplicate_groups),
        "extra_duplicate_paths": sum(len(group) - 1 for group in duplicate_groups),
        "duplicate_interpretation": "Identity only. Fixtures, source freezes, and evidence originals may intentionally repeat; no deletion authorized by this statistic.",
        "root_hia_sources": sum(name.startswith('hia/') and name.count('/') == 1 and name.endswith('.hepta') for name in paths),
        "hcsn_subdirectories_with_files": len({name.split('/')[2] for name in paths if name.startswith('tools/hcsn/') and name.count('/') > 2}),
        "registries": {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)} for name, data in registry_bytes.items()},
        "module_count": len(modules),
        "module_rows": module_rows,
        "cargo_binding_count": len(cargo),
        "missing_bound_cargo_manifests": [binding["packagePath"] for binding in cargo if binding["packagePath"] + '/Cargo.toml' not in paths],
        "unknown_cargo_module_ids": sorted({binding["module"] for binding in cargo if binding["module"] not in module_ids}),
    }
    if heads_file is not None:
        heads_bytes = heads_file.read_bytes()
        heads = [line.split() for line in heads_bytes.decode().splitlines() if line.strip()]
        if any(len(row) != 2 or not row[1].startswith('refs/heads/') for row in heads):
            raise ValueError("heads file must be an unmodified git ls-remote --heads output")
        report["remote_heads_snapshot"] = {
            "count": len(heads),
            "sha256": hashlib.sha256(heads_bytes).hexdigest(),
            "main": [sha for sha, ref in heads if ref == 'refs/heads/main'],
            "interpretation": "Advertised refs at capture time; not proof that every branch is integrated or semantically reviewed.",
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--heads-file", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = inventory(args.repo, args.revision, args.heads_file)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("commit", "tracked_entries", "module_count", "cargo_binding_count", "missing_bound_cargo_manifests", "unknown_cargo_module_ids")}))


if __name__ == "__main__":
    main()
