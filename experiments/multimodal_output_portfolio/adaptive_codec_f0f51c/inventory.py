"""Walk a shallow bare snapshot of all branch tips and check every main blob.

Run on a bare --no-single-branch --depth=1 --filter=blob:none clone and
a second repository with the main blobs. Does not check out or execute code.
"""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess

FOCUS = (
    "experiments/multimodal_output_portfolio",
    "codex-rs/hepta-neuron",
    "codex-rs/hepta-ndu",
    "codex-rs/hepta-bellman-operator",
    "codex-rs/hepta-agentd",
    "codex-rs/hepta-infer-worker-host",
    "codex-rs/hepta-learning-ledger",
)
TERMS = (
    "joint_entropic",
    "hcsn_qvi",
    "modality_portfolio",
    "multimodal_stem",
    "learning_iteration",
    "feedback_generation",
    "continuation",
    "encoder",
    "decoder",
    "hia",
)


def checked_batch(proc, oid, expected):
    proc.stdin.write(oid + b"\n")
    proc.stdin.flush()
    obj, kind, length = proc.stdout.readline().split()
    data = proc.stdout.read(int(length))
    if (
        obj != oid
        or kind != expected
        or len(data) != int(length)
        or proc.stdout.read(1) != b"\n"
    ):
        raise ValueError("incomplete git object")
    if sha1(kind + b" " + length + b"\0" + data).hexdigest().encode() != oid:
        raise ValueError("incorrect git object")
    return data


def audit(inventory, repo, table):
    meta = ["git", "--no-lazy-fetch", "--git-dir", str(inventory)]
    refs = subprocess.check_output(
        meta
        + [
            "for-each-ref",
            "--format=%(refname)%09%(objectname)%09%(tree)",
            "refs/heads",
        ]
    )
    entries = [line.split(b"\t") for line in refs.splitlines()]
    main, root = next((c, t) for r, c, t in entries if r == b"refs/heads/main")
    targets = [tuple(s.encode().split(b"/")) for s in FOCUS]
    blobs = set()
    trees = {}
    with subprocess.Popen(
        meta + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:

        @lru_cache(None)
        def walk(oid):
            data = checked_batch(proc, oid, b"tree")
            counts = Counter()
            kids = {}
            i = 0
            while i < len(data):
                j = data.index(0, i)
                mode, name = data[i:j].split(b" ", 1)
                child = data[j + 1 : j + 21].hex().encode()
                i = j + 21
                if mode == b"40000":
                    kids[name] = child
                    counts.update(walk(child))
                elif mode == b"160000":
                    counts["gitlinks"] += 1
                elif mode in (b"100644", b"100755", b"120000"):
                    blobs.add(child)
                    counts["paths"] += 1
                    if name.endswith(b".rs"):
                        counts["rust"] += 1
                    if name.endswith(b".hia"):
                        counts["hia"] += 1
                else:
                    raise ValueError(mode)
            if i != len(data):
                raise ValueError("invalid tree")
            trees[oid] = kids
            return counts

        def find(oid, parts):
            for part in parts:
                oid = trees.get(oid, {}).get(part)
            return oid

        rows = []
        focus = {key: Counter() for key in FOCUS}
        totals = Counter()
        for name, commit, tree in entries:
            counter = walk(tree)
            totals.update(counter)
            cols = [name, commit, tree] + [
                str(counter[k]).encode() for k in ("paths", "rust", "hia", "gitlinks")
            ]
            for key, parts in zip(FOCUS, targets, strict=True):
                t = find(tree, parts)
                focus[key][t] += 1
                cols.append(t or b"-")
            rows.append(b"\t".join(cols) + b"\n")
        proc.stdin.close()
    if proc.returncode:
        raise RuntimeError("tree reader")
    table.write_bytes(b"".join(rows))
    coverage = {}
    for key, parts in zip(FOCUS, targets, strict=True):
        versions = focus[key]
        current = find(root, parts)
        coverage[key] = dict(
            tips_present=len(entries) - versions[None],
            distinct_trees=len(set(versions) - {None}),
            main_tree=current.decode(),
            same_as_main=versions[current],
            main_paths=walk(current)["paths"],
        )
    local = ["git", "--no-lazy-fetch", "-C", str(repo)]
    listing = subprocess.check_output(local + ["ls-tree", "-r", "-z", main])
    seen = set()
    groups = {}
    probes = {term: Counter() for term in TERMS}
    regex = re.compile(b"|".join(t.encode() for t in TERMS), re.I)
    with subprocess.Popen(
        local + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        for record in listing.rstrip(b"\0").split(b"\0"):
            attrs, path = record.split(b"\t", 1)
            _, kind, oid = attrs.split()
            if kind == b"commit":
                continue
            seen.add(oid)
            data = checked_batch(proc, oid, b"blob")
            g = path.split(b"/")[0].decode() if b"/" in path else "[root]"
            counts = groups.setdefault(g, Counter())
            counts["paths"] += 1
            counts["bytes"] += len(data)
            if b"\0" in data:
                counts["with_nul"] += 1
                continue
            counts["lines"] += data.count(b"\n") + int(
                bool(data) and not data.endswith(b"\n")
            )
            if path.endswith(b".rs"):
                counts["rust"] += 1
            for key in set(v.lower().decode() for v in regex.findall(data)):
                probes[key][g] += 1
        proc.stdin.close()
    if (
        proc.returncode
        or sum(v["paths"] for v in groups.values()) != walk(root)["paths"]
    ):
        raise ValueError("incomplete main")
    return dict(
        main=main.decode(),
        root=root.decode(),
        ref_count=len(entries),
        ref_sha256=sha256(refs).hexdigest(),
        table_sha256=sha256(table.read_bytes()).hexdigest(),
        distinct_commits=len(set(c for _, c, _ in entries)),
        distinct_roots=len(set(t for _, _, t in entries)),
        verified_trees=len(trees),
        referenced_unique_blobs=len(blobs),
        sums_over_tips=totals,
        focus=coverage,
        main_totals=walk(root),
        main_distinct_blobs=len(seen),
        main_groups=groups,
        main_case_insensitive_substring_files=probes,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("inventory", "repo", "table"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            audit(args.inventory, args.repo, args.table), indent=2, sort_keys=True
        )
    )
