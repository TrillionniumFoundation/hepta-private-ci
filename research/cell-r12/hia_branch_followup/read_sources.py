#!/usr/bin/env python3
"""Hash selected source blobs without executing them; byte reads are not review."""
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

from rebuild import require, sha256, write_csv, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    out = args.output
    args.cache.mkdir(parents=True, exist_ok=True)
    with lzma.open(out / "selected_paths.csv.xz", "rt", newline="") as stream:
        paths = list(csv.DictReader(stream))
    with gzip.open(out / "heads.csv.gz", "rt", newline="") as stream:
        heads = list(csv.DictReader(stream))
    acquisition = json.loads((out / "blob_acquisition.json").read_text())
    requested = set(acquisition["requested_source_blobs"])
    tree_heads = collections.defaultdict(list)
    for row in heads:
        tree_heads[row["tree"]].append(row)
    by_blob = collections.defaultdict(list)
    language_rows = collections.defaultdict(list)
    for row in paths:
        if row["kind"] == "blob" and row["oid"] in requested:
            by_blob[row["oid"]].append(row)
        if "language_extension" in row["tags"].split(";"):
            language_rows[(row["path"], row["oid"])].append(row)
    require(set(by_blob) == requested, "blob request is outside path bindings")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    process = subprocess.Popen(
        ["git", "--git-dir", str(args.git_dir), "cat-file", "--batch"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    blobs = []
    for oid in sorted(requested):
        process.stdin.write((oid + "\n").encode())
        process.stdin.flush()
        header = process.stdout.readline().decode().strip().split()
        require(len(header) == 3 and header[0] == oid and header[1] == "blob", "missing or wrong object: " + oid)
        size = int(header[2])
        body = process.stdout.read(size)
        require(len(body) == size and process.stdout.read(1) == b"\n", "truncated Git object")
        actual = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + body).hexdigest()
        require(actual == oid, "Git blob hash mismatch: " + oid)
        utf8 = True
        try:
            body.decode("utf-8")
        except UnicodeDecodeError:
            utf8 = False
        (args.cache / oid).write_bytes(body)
        rows = by_blob[oid]
        blobs.append({
            "oid": oid, "bytes": size, "sha256": sha256(body), "git_hash_verified": True,
            "utf8": utf8, "newline_lines": body.count(b"\n") + int(bool(body) and not body.endswith(b"\n")),
            "path_count": len({r["path"] for r in rows}), "root_tree_count": len({r["tree"] for r in rows}),
            "representative_path": min(r["path"] for r in rows),
        })
    process.stdin.close()
    require(process.wait() == 0, "Git cat-file failed")
    metadata = {row["oid"]: row for row in blobs}
    language = []
    for (path, oid), rows in sorted(language_rows.items()):
        require(oid in metadata, "unread language source")
        bound_heads = [h for row in rows for h in tree_heads[row["tree"]]]
        representative = min(bound_heads, key=lambda h: h["branch"])
        language.append({
            "path": path, "oid": oid, "bytes": metadata[oid]["bytes"],
            "sha256": metadata[oid]["sha256"], "newline_lines": metadata[oid]["newline_lines"],
            "head_count": len(bound_heads), "commit_count": len({h["sha"] for h in bound_heads}),
            "tree_count": len(rows), "representative_branch": representative["branch"],
            "representative_commit": representative["sha"], "representative_tree": representative["tree"],
        })
    summary = {
        "schema": 1, "source_blob_count": len(blobs), "source_blob_bytes": sum(row["bytes"] for row in blobs),
        "source_blob_newline_lines": sum(row["newline_lines"] for row in blobs),
        "source_blob_utf8_count": sum(row["utf8"] for row in blobs),
        "language_path_blob_pairs": len(language), "language_unique_blobs": len({row["oid"] for row in language}),
        "language_unique_blob_bytes": sum(metadata[oid]["bytes"] for oid in {row["oid"] for row in language}),
        "language_unique_blob_newline_lines": sum(metadata[oid]["newline_lines"] for oid in {row["oid"] for row in language}),
        "language_heads_union": len({h["branch"] for rows in language_rows.values() for r in rows for h in tree_heads[r["tree"]]}),
        "all_requested_blobs_read_and_git_hash_verified": True,
        "semantic_review_of_all_source_blobs": False, "test_execution": False,
        "source_suffixes": acquisition["source_suffixes"],
    }
    write_csv(out / "read_blobs.csv.gz", list(blobs[0]), blobs)
    write_csv(out / "language_catalog.csv", list(language[0]), language)
    write_json(out / "source_read_summary.json", summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
