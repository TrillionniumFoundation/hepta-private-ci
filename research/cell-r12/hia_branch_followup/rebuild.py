#!/usr/bin/env python3
"""Bind frozen HIA-named refs to exact Git objects; no fetch, checkout or ref writes.

Path membership is not semantic review or execution. All source objects must
already be present in the supplied repository.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import re
import subprocess


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")


def write_csv(path, keys, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=keys, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = stream.getvalue().encode()
    if path.suffix == ".gz":
        data = gzip.compress(data, mtime=0)
    elif path.suffix == ".xz":
        data = lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=6)
    path.write_bytes(data)


def read_csv(path):
    with gzip.open(path, "rt", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def path_tags(path, keys):
    lower = path.lower()
    tags = []
    if lower.endswith((".hia", ".hepta")):
        tags.append("language_extension")
    for token in ("cell", "role", "native", "hia"):
        if token in lower:
            tags.append("path_contains_" + token)
    if path in keys:
        tags.append("original_key_path")
    if lower == "docs/evidence/claims.json" or lower.startswith(("docs/learning/", "docs/modules/learning.")):
        tags.append("learning_documentation")
    if re.match(r"codex-rs/hepta-(neuron|intelligence|plasticity|runtime|cns|agentd)/", lower):
        tags.append("related_crate")
    if ("readme" in lower or "claim" in lower or "algorithm_status" in lower) and (
        "hepta" in lower or "hia" in lower or "cell" in lower or lower.startswith("research/")
    ):
        tags.append("capability_document_path")
    return tags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--tree-cache", type=Path)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    if args.tree_cache is not None:
        args.tree_cache.mkdir(parents=True, exist_ok=True)
    refs_path = args.inventory / "reserved_hia_refs.csv.gz"
    _, refs = read_csv(refs_path)
    key_fields, _ = read_csv(args.inventory / "bindings.csv.gz")
    keys = key_fields[1:]
    require(key_fields[0] == "branch", "unexpected original binding columns")
    current = {}
    for line in (args.inventory / "current.tsv").read_text().splitlines():
        oid, ref = line.split()
        require(ref.startswith("refs/heads/"), "non-head reference")
        name = ref.removeprefix("refs/heads/")
        require(name not in current, "duplicate frozen name")
        current[name] = oid
    expected = {name: oid for name, oid in current.items() if "hia" in name.lower()}
    require(len(refs) == len(expected), "reference count mismatch")
    require({r["branch"]: r["sha"] for r in refs} == expected, "reference binding mismatch")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

    def git(*parts):
        return subprocess.run(
            ["git", "--git-dir", str(args.git_dir), *parts],
            capture_output=True, check=True, env=env,
        ).stdout

    def object_body(kind, oid):
        require(re.fullmatch(r"[0-9a-f]{40}", oid) is not None, "invalid object name")
        body = git("cat-file", kind, oid)
        actual = hashlib.sha1(kind.encode() + b" " + str(len(body)).encode() + b"\0" + body).hexdigest()
        require(actual == oid, "Git object hash mismatch: " + oid)
        return body

    before_refs = git("for-each-ref", "--format=%(refname) %(objectname)")
    commits = []
    commit_tree = {}
    for oid in sorted(set(expected.values())):
        body = object_body("commit", oid)
        header = body.split(b"\n\n", 1)[0].decode()
        first = header.splitlines()[0]
        require(re.fullmatch(r"tree [0-9a-f]{40}", first) is not None, "invalid commit tree")
        tree = first.split()[1]
        commit_tree[oid] = tree
        commits.append({
            "sha": oid, "tree": tree, "commit_bytes": len(body),
            "commit_body_sha256": sha256(body), "git_hash_verified": True,
            "parent_oids": ";".join(line.split()[1] for line in header.splitlines() if line.startswith("parent ")),
        })
    tree_stats = []
    selected = []
    tree_keys = {}
    all_paths = set()
    selected_paths = set()
    selected_blobs = set()
    language_paths = set()
    language_blobs = set()
    counts_per_tree = {}
    languages_per_tree = {}
    for tree in sorted(set(commit_tree.values())):
        tree_body = object_body("tree", tree)
        raw = git("ls-tree", "-r", "-z", "--full-tree", tree)
        if args.tree_cache is not None:
            (args.tree_cache / tree).write_bytes(raw)
        lookup = {}
        modes = collections.Counter()
        kinds = collections.Counter()
        extensions = collections.Counter()
        tags_count = collections.Counter()
        file_count = 0
        language_count = 0
        seen = set()
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, path_bytes = entry.split(b"\t", 1)
            mode, kind, oid = metadata.decode().split()
            path = path_bytes.decode("utf-8")
            require(path not in seen, "duplicate path")
            seen.add(path)
            modes[mode] += 1
            kinds[kind] += 1
            extensions[Path(path).suffix.lower()] += 1
            file_count += 1
            all_paths.add(path)
            if path in keys:
                lookup[path] = oid
            tags = path_tags(path, keys)
            if tags:
                selected.append({"tree": tree, "path": path, "mode": mode, "kind": kind, "oid": oid, "tags": ";".join(tags)})
                selected_paths.add(path)
                if kind == "blob":
                    selected_blobs.add(oid)
                tags_count.update(tags)
            if "language_extension" in tags:
                language_count += 1
                language_paths.add(path)
                if kind == "blob":
                    language_blobs.add(oid)
        tree_keys[tree] = lookup
        counts_per_tree[tree] = file_count
        languages_per_tree[tree] = language_count
        tree_stats.append({
            "tree": tree, "root_tree_body_sha256": sha256(tree_body), "root_git_hash_verified": True,
            "ls_tree_sha256": sha256(raw), "ls_tree_bytes": len(raw),
            "path_count": file_count, "language_extension_count": language_count,
            "modes": json.dumps(modes, sort_keys=True), "kinds": json.dumps(kinds, sort_keys=True),
            "extensions": json.dumps(extensions, sort_keys=True), "tag_counts": json.dumps(tags_count, sort_keys=True),
        })
    heads = [{
        **row, "tree": commit_tree[row["sha"]],
        "path_count": counts_per_tree[commit_tree[row["sha"]]],
        "language_extension_count": languages_per_tree[commit_tree[row["sha"]]],
    } for row in sorted(refs, key=lambda r: r["branch"])]
    bindings = [{"branch": row["branch"], **{
        key: tree_keys[row["tree"]].get(key, "") for key in keys
    }} for row in heads]
    after_refs = git("for-each-ref", "--format=%(refname) %(objectname)")
    require(before_refs == after_refs, "audit changed local refs")
    summary = {
        "schema": 1, "scope": "frozen HIA-name substring subset; content is not classified by branch name",
        "input_sha256": {p.name: sha256(p.read_bytes()) for p in [refs_path, args.inventory / "current.tsv", args.inventory / "bindings.csv.gz"]},
        "heads": len(heads), "unique_commits": len(commits), "unique_root_trees": len(tree_stats),
        "recursive_path_occurrences_by_unique_tree": sum(counts_per_tree.values()),
        "unique_paths": len(all_paths), "selected_path_occurrences_by_unique_tree": len(selected),
        "selected_unique_paths": len(selected_paths), "selected_unique_blob_oids": len(selected_blobs),
        "language_path_occurrences_by_unique_tree": sum(languages_per_tree.values()),
        "language_path_occurrences_by_head": sum(r["language_extension_count"] for r in heads),
        "language_unique_paths": len(language_paths), "language_unique_blob_oids": len(language_blobs),
        "heads_with_language_extension": sum(bool(r["language_extension_count"]) for r in heads),
        "original_keys": keys, "key_binding_cells": len(heads) * len(keys),
        "key_presence_by_head": {key: sum(bool(row[key]) for row in bindings) for key in keys},
        "local_refs_unchanged": True, "local_refs_sha256": sha256(before_refs),
        "semantic_review_of_all_paths": False, "test_execution": False,
    }
    write_csv(out / "commits.csv.gz", list(commits[0]), commits)
    write_csv(out / "heads.csv.gz", list(heads[0]), heads)
    write_csv(out / "trees.csv.gz", list(tree_stats[0]), tree_stats)
    write_csv(out / "selected_paths.csv.xz", ["tree", "path", "mode", "kind", "oid", "tags"], selected)
    write_csv(out / "bindings.csv.gz", ["branch", *keys], bindings)
    write_json(out / "inventory_summary.json", summary)
    print(json.dumps({key: value for key, value in summary.items() if key not in ("original_keys", "key_presence_by_head", "input_sha256")}, sort_keys=True))


if __name__ == "__main__":
    main()
