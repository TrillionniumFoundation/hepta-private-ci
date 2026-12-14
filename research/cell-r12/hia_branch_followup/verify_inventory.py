#!/usr/bin/env python3
"""Verify frozen path/byte bindings. This does not execute reviewed source."""
import argparse
import collections
import csv
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess

from rebuild import require, sha256, write_json


def rows(path):
    opener = lzma.open if path.suffix == ".xz" else gzip.open
    with opener(path, "rt", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--tree-cache", type=Path, required=True)
    parser.add_argument("--source-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    out = args.output
    summary = json.loads((out / "inventory_summary.json").read_text())
    encoding = json.loads((out / "selected_paths_encoding.json").read_text())
    packed = (out / encoding["current_filename"]).read_bytes()
    require(len(packed) == encoding["current_xz"]["bytes"] and sha256(packed) == encoding["current_xz"]["sha256"], "XZ identity mismatch")
    csv_bytes = lzma.decompress(packed)
    require(len(csv_bytes) == encoding["csv"]["bytes"] and sha256(csv_bytes) == encoding["csv"]["sha256"], "CSV identity mismatch")
    for name, expected in summary["input_sha256"].items():
        require(sha256((args.inventory / name).read_bytes()) == expected, "input checksum changed")
    heads = rows(out / "heads.csv.gz")
    frozen = rows(args.inventory / "reserved_hia_refs.csv.gz")
    require(len({r["branch"] for r in heads}) == len(heads), "duplicate head")
    require({r["branch"]: r["sha"] for r in heads} == {r["branch"]: r["sha"] for r in frozen}, "frozen heads changed")
    head_map = {r["branch"]: r for r in heads}
    commit_tree = {r["sha"]: r["tree"] for r in heads}
    commits = rows(out / "commits.csv.gz")
    require({r["sha"]: r["tree"] for r in commits} == commit_tree, "commit/tree mismatch")
    selected = rows(out / "selected_paths.csv.xz")
    primary_by_tree = collections.defaultdict(list)
    all_by_tree = collections.defaultdict(list)
    for row in selected:
        primary_by_tree[row["tree"]].append(row)
        all_by_tree[row["tree"]].append(row)
    supplement_names = ["supplemental_research", "supplemental_evolve", "supplemental_followup"]
    supplements = [r for name in supplement_names for r in rows(out / (name + "_paths.csv.gz"))]
    for row in supplements:
        head = head_map[row["branch"]]
        require((row["sha"], row["tree"]) == (head["sha"], head["tree"]), "unfrozen supplemental reference")
        all_by_tree[row["tree"]].append(row)
    ancillary = json.loads((out / "supplemental_sources.json").read_text())
    for row in ancillary:
        all_by_tree[commit_tree[row["sha"]]].append(row)
    bindings = rows(out / "bindings.csv.gz")
    keys = list(bindings[0])[1:]
    key_lookup = {}
    language = set()
    language_trees = set()
    total_paths = 0
    trees = rows(out / "trees.csv.gz")
    require({r["tree"] for r in trees} == set(commit_tree.values()), "missing root tree")
    for record in trees:
        tree = record["tree"]
        raw = (args.tree_cache / tree).read_bytes()
        require(sha256(raw) == record["ls_tree_sha256"], "full-tree byte mismatch")
        wanted = {r["path"] for r in all_by_tree[tree]} | set(keys)
        found = {}
        mandatory = set()
        seen = set()
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, path = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            path = path.decode()
            require(path not in seen, "duplicate tree path")
            seen.add(path)
            lower = path.lower()
            if any(token in lower for token in ("cell", "role", "native", "hia")) or lower.endswith((".hia", ".hepta")):
                mandatory.add(path)
            if lower.endswith((".hia", ".hepta")):
                language.add((path, oid))
                language_trees.add(tree)
            if path in wanted:
                found[path] = (mode, kind, oid)
        require(len(seen) == int(record["path_count"]), "tree count mismatch")
        require(mandatory <= {r["path"] for r in primary_by_tree[tree]}, "mandatory paths omitted")
        total_paths += len(seen)
        for row in all_by_tree[tree]:
            actual = found.get(row["path"])
            require(actual is not None and actual[2] == row["oid"], "file binding mismatch")
            if "mode" in row:
                require(actual[:2] == (row["mode"], row["kind"]), "file mode/type mismatch")
        key_lookup[tree] = {key: found[key][2] if key in found else "" for key in keys}
    for row in bindings:
        require({key: row[key] for key in keys} == key_lookup[head_map[row["branch"]]["tree"]], "key binding mismatch")
    with (out / "language_catalog.csv").open(newline="") as stream:
        require({(r["path"], r["oid"]) for r in csv.DictReader(stream)} == language, "language catalog incomplete")
    metadata = {}
    source_rows = rows(out / "read_blobs.csv.gz") + [r for name in supplement_names for r in rows(out / (name + "_blobs.csv.gz"))] + ancillary
    for row in source_rows:
        identity = (int(row["bytes"]), row["sha256"])
        require(row["oid"] not in metadata or metadata[row["oid"]] == identity, "conflicting byte identity")
        metadata[row["oid"]] = identity
    for oid, (size, expected) in metadata.items():
        body = (args.source_cache / oid).read_bytes()
        require(len(body) == size and sha256(body) == expected, "source cache mismatch")
        require(hashlib.sha1(b"blob " + str(size).encode() + b"\0" + body).hexdigest() == oid, "source Git identity mismatch")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    local_refs = subprocess.check_output(["git", "--git-dir", str(args.git_dir), "for-each-ref", "--format=%(refname) %(objectname)"], env=env)
    require(sha256(local_refs) == summary["local_refs_sha256"], "local refs changed")
    result = {
        "status": "passed", "frozen_heads": len(heads), "commits": len(commits), "root_trees": len(trees),
        "full_tree_path_occurrences": total_paths, "primary_selected_path_rows": len(selected),
        "key_binding_cells": len(bindings) * len(keys), "language_path_blob_pairs": len(language),
        "language_head_count": sum(h["tree"] in language_trees for h in heads),
        "supplemental_reference_path_rows": len(supplements), "ancillary_binding_records": len(ancillary),
        "source_manifest_records_before_dedup": len(source_rows), "unique_read_blob_objects": len(metadata),
        "unique_read_blob_bytes": sum(identity[0] for identity in metadata.values()),
        "all_recorded_source_git_hashes_verified": True, "local_refs_unchanged": True,
        "source_execution": False, "runtime_or_learning_qualification": False,
    }
    write_json(out / "verification.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
