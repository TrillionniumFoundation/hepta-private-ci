"""Inventory all origin tip trees from a depth-one blobless clone. No checkout needed."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", "--no-lazy-fetch", *args])


def main(snapshot, output):
    refs = dict(line.split("\t", 1)[::-1] for line in snapshot.read_text().splitlines())
    if not refs or "main" not in refs:
        raise ValueError("expected git for-each-ref objectname TAB branch")
    proc = subprocess.Popen(["git", "--no-lazy-fetch", "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def obj(oid, kind):
        proc.stdin.write(oid + b"\n")
        proc.stdin.flush()
        head = proc.stdout.readline().split()
        if len(head) != 3 or head[:2] != [oid, kind]:
            raise ValueError((oid, head))
        raw = proc.stdout.read(int(head[2]))
        if proc.stdout.read(1) != b"\n":
            raise ValueError("short object")
        return raw

    leaves = set()
    trees = set()
    # Entries are summed for each distinct path, even for a reused subtree.
    @lru_cache(None)
    def summarize(oid):
        trees.add(oid)
        data = obj(oid, b"tree")
        at = 0
        counts = [0] * 6
        while at < len(data):
            end = data.index(b"\0", at)
            mode, name = data[at:end].split(b" ", 1)
            child = data[end + 1:end + 21].hex().encode()
            at = end + 21
            if mode == b"40000":
                counts = [a + b for a, b in zip(counts, summarize(child), strict=True)]
            else:
                leaves.add(child)
                counts[0] += 1
                counts[1] += name.endswith(b".rs")
                counts[2] += name.endswith((b".hepta", b".hia"))
                counts[3] += name == b"cell_mem_credit_owner.rs"
                counts[4] += name == b"joint_module_roles.json"
                counts[5] += mode == b"160000"
        return tuple(counts)

    rows = {}
    roots = {}
    for sha in sorted(set(refs.values())):
        root = obj(sha.encode(), b"commit").splitlines()[0].split()[1]
        roots[sha] = root.decode()
        rows[sha] = summarize(root)
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("git object reader failed")
    names = ["paths", "rust", "hia", "credit_owner_filename", "joint_manifest_filename", "gitlinks"]
    selected = ["main", "rewrite/hia-native", "rewrite/hia-integrated97-candidate-758fa3df",
                "research/seven-cell-numerics-20261213-3f9c", "research/cell-native-gate-pair-20261221-aaa23",
                "feat/cell-mem-credit-fcf2-20261224"]
    result = {
        "scope": "all referenced tip trees, no ancestry traversal, filename counts only",
        "snapshot_sha256": sha256(snapshot.read_bytes()).hexdigest(),
        "branches": len(refs), "unique_commits": len(rows), "unique_roots": len(set(roots.values())),
        "unique_tree_objects": len(trees), "unique_leaf_ids": len(leaves),
        "branches_containing": {key:sum(rows[s][i] > 0 for s in refs.values()) for i,key in enumerate(names)},
        "branches_containing_both_owner_and_manifest": sum(bool(rows[s][3] and rows[s][4]) for s in refs.values()),
        "selected": {}
    }
    for ref in selected:
        if ref not in refs:
            continue
        sha = refs[ref]
        ls = git("ls-tree", "-r", "-z", "--name-only", sha).split(b"\0")[:-1]
        if len(ls) != rows[sha][0]:
            raise ValueError(ref)
        result["selected"][ref] = {
            "sha": sha, "root": roots[sha], **dict(zip(names, rows[sha], strict=True)),
            "directories": dict(Counter(p.split(b"/", 1)[0].decode() if b"/" in p else "." for p in ls))
        }
    output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
