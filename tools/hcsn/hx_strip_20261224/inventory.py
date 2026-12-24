"""Git object coverage for one pinned tree plus all locally fetched branch tips."""

import collections
import functools
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

BASE = "fd736034772fe27e3b7717aca8883909eea30843"
MATCH = re.compile(rb"hcsn|rollover[-_ ]risk|he[- ]xiong|continuous[-_ ]spiking", re.I)


def git(*args):
    return subprocess.check_output(["git", *args])


def tip_data(refs):
    """Resolve either live local refs or the ordered, name-free commit manifest."""
    meta = {}
    if refs == "--snapshot":
        raw = Path(__file__).with_name("heads.txt").read_bytes()
        if (
            hashlib.sha256(raw).hexdigest()
            != "de72bab9b0f6de2b4f86967b51a1a5d8439185c54741743fee4d3329671fd30d"
        ):
            raise ValueError("unexpected head snapshot")
        ids = raw.splitlines()
        request = b"".join(oid + b"^{tree}\n" for oid in ids)
        trees = subprocess.check_output(
            ["git", "cat-file", "--batch-check=%(objectname)"], input=request
        ).splitlines()
        if any(not re.fullmatch(b"[a-f0-9]{40}", tree) for tree in trees):
            raise ValueError("fetch pinned commits and their trees before replay")
        tips = list(zip(ids, trees, strict=True))
    else:
        raw = git("for-each-ref", "--format=%(objectname) %(tree) %(refname)", refs)
        if not raw:
            raise ValueError("fetch branch heads first")
        meta["tip_manifest_sha256"] = hashlib.sha256(raw).hexdigest()
        tips = [(oid, tree) for oid, tree, _ in (row.split() for row in raw.splitlines())]
    meta["head_tree_pairs_sha256"] = hashlib.sha256(
        b"".join(oid + b" " + tree + b"\n" for oid, tree in tips)
    ).hexdigest()
    return tips, meta


def inventory(refs):
    # Read objects directly. Never follow a symlink or recursively load a gitlink.
    p = subprocess.Popen(
        ["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )

    def get(sha, kind):
        p.stdin.write(sha + b"\n")
        p.stdin.flush()
        identity, typ, size = p.stdout.readline().split()
        data = p.stdout.read(int(size))
        if (
            p.stdout.read(1) != b"\n"
            or typ != kind
            or identity != sha
            or hashlib.sha1(typ + b" " + size + b"\0" + data).hexdigest().encode() != sha
        ):
            raise ValueError(sha)
        return data

    seen = set()
    related = set()

    @functools.cache
    def visit(tree):
        data = get(tree, b"tree")
        pos = files = hits = links = 0
        while pos < len(data):
            end = data.index(b"\0", pos)
            mode, name = data[pos:end].split(b" ", 1)
            oid = data[end + 1 : end + 21].hex().encode()
            pos = end + 21
            if mode == b"160000":
                links += 1
                continue
            if mode == b"40000":
                n, h, k = visit(oid)
                links += k
            else:
                seen.add(oid)
                n, h = 1, 0
            files += n
            if MATCH.search(name):
                hits += n
                related.add(oid)
            else:
                hits += h
        return files, hits, links

    tips, manifest_info = tip_data(refs)
    counts = [visit(tree) for _, tree in tips]
    base = git("rev-parse", BASE + "^{tree}").strip()
    baseline = visit(base)
    summary = collections.Counter()
    roots = collections.Counter()
    related_roots = collections.Counter()
    unique = set()
    content = hashlib.sha256()
    for item in git("ls-tree", "--full-tree", "-rz", BASE).split(b"\0")[:-1]:
        meta, path = item.split(b"\t", 1)
        mode, kind, oid = meta.split()
        if kind != b"blob":
            continue
        data = get(oid, b"blob")
        unique.add(oid)
        content.update(item + b"\0" + hashlib.sha256(data).digest())
        summary["paths"] += 1
        summary["bytes"] += len(data)
        summary["symlinks"] += mode == b"120000"
        summary["lfs_pointers"] += data.startswith(b"version https://git-lfs.github.com/spec/v1")
        root = path.split(b"/")[0].decode() if b"/" in path else "(root)"
        roots[root] += 1
        binary = b"\0" in data
        summary["contains_NUL"] += binary
        in_text = not binary and bool(MATCH.search(data))
        summary["text_hits"] += in_text
        if MATCH.search(path) or in_text:
            related_roots[root] += 1
    p.stdin.close()
    if p.wait() or baseline[0] != summary["paths"]:
        raise RuntimeError("incomplete inventory")
    return dict(
        commit=BASE,
        tree=base.decode(),
        main=summary,
        unique_main_blobs=len(unique),
        main_paths_by_root=roots,
        main_path_or_text_hits=related_roots,
        main_path_hits=baseline[1],
        main_gitlinks=baseline[2],
        content_index_sha256=content.hexdigest(),
        **manifest_info,
        heads=len(tips),
        tip_commits=len({r[0] for r in tips}),
        root_trees=len({r[1] for r in tips}),
        walked_trees=visit.cache_info().currsize,
        all_referenced_blobs=len(seen),
        heads_with_matching_paths=sum(h > 0 for n, h, k in counts),
        matching_tree_or_leaf_ids=len(related),
        max_paths=max(n for n, h, k in counts),
    )


if __name__ == "__main__":
    print(json.dumps(inventory(sys.argv[1]), indent=2, sort_keys=True))
