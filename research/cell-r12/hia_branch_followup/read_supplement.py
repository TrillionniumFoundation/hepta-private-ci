#!/usr/bin/env python3
"""Read exact reviewer-selected sources after validating frozen head/path bindings.

Optional fetch only adds objects to an audit repository; it writes no refs and
does not execute, check out, or modify any reviewed source.
"""
import argparse
import collections
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

from rebuild import require, sha256, write_csv, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--tree-cache", type=Path, required=True)
    parser.add_argument("--source-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    require(re.fullmatch(r"[a-z0-9_]+", args.name) is not None, "invalid artifact prefix")
    out = args.output
    with gzip.open(out / "heads.csv.gz", "rt", newline="") as stream:
        heads = {row["branch"]: row for row in csv.DictReader(stream)}
    with gzip.open(out / "trees.csv.gz", "rt", newline="") as stream:
        tree_digests = {row["tree"]: row["ls_tree_sha256"] for row in csv.DictReader(stream)}
    if args.input.suffix == ".gz":
        with gzip.open(args.input, "rt", newline="") as stream:
            bindings = list(csv.DictReader(stream))
    else:
        requests = json.loads(args.input.read_text())
        bindings = [{
            "branch": ref["branch"], "sha": ref["commit"],
            "tree": heads[ref["branch"]]["tree"], "path": request["path"], "oid": request["oid"],
        } for request in requests for ref in request["refs"]]
    by_tree = collections.defaultdict(list)
    for row in bindings:
        head = heads[row["branch"]]
        require((head["sha"], head["tree"]) == (row["sha"], row["tree"]), "unfrozen reference")
        by_tree[row["tree"]].append(row)
    for tree, rows in by_tree.items():
        raw = (args.tree_cache / tree).read_bytes()
        require(sha256(raw) == tree_digests[tree], "tree-cache checksum mismatch")
        wanted = {row["path"] for row in rows}
        found = {}
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            metadata, path = entry.split(b"\t", 1)
            path = path.decode("utf-8")
            if path in wanted:
                mode, kind, oid = metadata.decode().split()
                require(kind == "blob", "supplement is not a file blob")
                found[path] = oid
        for row in rows:
            require(found.get(row["path"]) == row["oid"], "supplemental path binding mismatch")
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

    def git(*parts, **kwargs):
        return subprocess.run(
            ["git", "--git-dir", str(args.git_dir), *parts],
            capture_output=True, env=env, check=True, **kwargs,
        ).stdout

    before_refs = git("for-each-ref", "--format=%(refname) %(objectname)")
    oids = sorted({row["oid"] for row in bindings})
    checked = git("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)", input=("\n".join(oids) + "\n").encode())
    missing = [line.split()[0].decode() for line in checked.splitlines() if line.split()[1] == b"missing"]
    require(args.fetch or not missing, "missing objects; explicitly use --fetch to retrieve")
    started = time.monotonic()
    batches = []
    for offset in range(0, len(missing), 700):
        chunk = missing[offset:offset + 700]
        stdout = git("fetch", "--filter=blob:none", "--no-tags", "--no-write-fetch-head", "origin", *chunk)
        batches.append({"batch": offset // 700, "requested": len(chunk), "exit_code": 0, "stdout_sha256": sha256(stdout)})
    args.source_cache.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(
        ["git", "--git-dir", str(args.git_dir), "cat-file", "--batch"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    blobs = []
    for oid in oids:
        process.stdin.write((oid + "\n").encode())
        process.stdin.flush()
        header = process.stdout.readline().decode().split()
        require(len(header) == 3 and header[0] == oid and header[1] == "blob", "missing blob")
        size = int(header[2])
        body = process.stdout.read(size)
        require(len(body) == size and process.stdout.read(1) == b"\n", "truncated object")
        require(hashlib.sha1(b"blob " + str(size).encode() + b"\0" + body).hexdigest() == oid, "Git blob hash mismatch")
        body.decode("utf-8")
        (args.source_cache / oid).write_bytes(body)
        blobs.append({
            "oid": oid, "bytes": size, "sha256": sha256(body), "git_hash_verified": True, "utf8": True,
            "newline_lines": body.count(b"\n") + int(bool(body) and not body.endswith(b"\n")),
        })
    process.stdin.close()
    require(process.wait() == 0, "Git read failed")
    after_refs = git("for-each-ref", "--format=%(refname) %(objectname)")
    require(before_refs == after_refs, "local references changed")
    receipt = {
        "schema": 1, "input_sha256": sha256(args.input.read_bytes()),
        "bound_reference_path_rows": len(bindings), "root_trees": len(by_tree),
        "path_blob_pairs": len({(r["path"], r["oid"]) for r in bindings}), "unique_blobs": len(blobs),
        "bytes": sum(r["bytes"] for r in blobs), "newline_lines": sum(r["newline_lines"] for r in blobs),
        "all_git_hashes_verified": True, "batches": batches, "elapsed_seconds": time.monotonic() - started,
        "local_refs_unchanged": True, "remote_ref_mutations": False, "source_execution": False,
    }
    write_csv(out / (args.name + "_paths.csv.gz"), list(bindings[0]), bindings)
    write_csv(out / (args.name + "_blobs.csv.gz"), list(blobs[0]), blobs)
    write_json(out / (args.name + "_receipt.json"), receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
