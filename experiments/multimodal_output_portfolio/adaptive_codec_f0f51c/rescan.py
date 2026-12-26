"""Validate a newer all-heads snapshot against the first verified content ledger."""

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

import inventory
import material

HERE = Path(__file__).resolve().parent
BASE = HERE / "material_v1.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(rows):
    h = hashlib.sha256()
    for oid, n, d, flags in sorted(rows):
        h.update(f"{oid} {n} {d} {flags}\n".encode())
    return h.hexdigest()


def roster(file):
    result = {}
    for line in file.read_text().splitlines():
        oid, name, *_ = line.split("\t")
        if name in result or not name.startswith("refs/heads/") or len(oid) != 40:
            raise ValueError("branches")
        result[name] = oid
    return result


def read_trees(repo, live):
    git = ["git", "--no-lazy-fetch", "-C", str(repo)]
    trees = {}
    roots = {}
    blobs = set()
    with subprocess.Popen(
        git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as p:

        def visit(oid):
            if oid in trees:
                return trees[oid]
            entries = Counter()
            body = inventory.checked_batch(p, oid, b"tree")
            offset = 0
            while offset < len(body):
                j = body.index(0, offset)
                mode, label = body[offset:j].split(b" ", 1)
                value = body[j + 1 : j + 21].hex().encode()
                offset = j + 21
                if mode == b"40000":
                    entries.update(visit(value))
                elif mode in (b"100644", b"100755", b"120000"):
                    blobs.add(value.decode())
                    entries["paths"] += 1
                    entries["hia"] += int(label.endswith(b".hia"))
                    entries["rust"] += int(label.endswith(b".rs"))
                elif mode == b"160000":
                    entries["links"] += 1
                else:
                    raise ValueError("mode")
            if offset != len(body):
                raise ValueError("length")
            trees[oid] = entries
            return entries

        for c in sorted(set(live.values())):
            commit = inventory.checked_batch(p, c.encode(), b"commit")
            typ, ptr = commit.split(b"\n", 1)[0].split()
            if typ != b"tree":
                raise ValueError("root")
            roots[c] = ptr
            visit(ptr)
        p.stdin.close()
    if p.returncode:
        raise OSError("objects")
    return trees, roots, blobs


def new_objects(repo, folder, ids):
    git = ["git", "--no-lazy-fetch", "-C", str(repo)]
    rows = subprocess.check_output(
        git + ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
        input=b"".join((oid + "\n").encode() for oid in sorted(ids)),
    ).splitlines()
    if len(rows) != len(ids):
        raise ValueError("lookup")
    avail = [l.split()[0] for l in rows if l.endswith(b" blob")]
    missing = [l.split()[0] for l in rows if l.endswith(b" missing")]
    if len(avail) + len(missing) != len(ids):
        raise ValueError("type")
    print("new local and to read", len(avail), len(missing), flush=True)
    receipt = material.scan(repo, avail)
    print("local bytes", sum(t[1] for t in receipt), flush=True)
    for j in range(0, len(missing), 512):
        keys = missing[j : j + 512]
        f = folder / ("objects-" + sha(b"".join(keys)) + ".json")
        if not f.exists():
            # Do not use an alternate when fetching independent blob receipts.
            alt = os.environ.pop("GIT_ALTERNATE_OBJECT_DIRECTORIES", None)
            try:
                batch = material.fetch(folder, keys)
            finally:
                if alt is not None:
                    os.environ["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = alt
            with f.open("x") as out:
                print(json.dumps(batch), file=out)
        batch = json.loads(f.read_text())
        if [t[0].encode() for t in batch] != keys:
            raise ValueError("new ledger")
        print(j, len(batch), sum(t[1] for t in batch), flush=True)
        receipt.extend(batch)
    if {t[0] for t in receipt} != ids:
        raise ValueError("missing new object")
    return receipt


def run(repo, folder, batches, old, heads, output):
    first = json.loads(BASE.read_text())
    before, now = roster(old), roster(heads)
    changed = {k: v for k, v in now.items() if before.get(k) != v}
    existing = {}
    for path in sorted(batches.glob("part-*.json")):
        for row in json.loads(path.read_text()):
            if row[0] in existing:
                raise ValueError("duplicate")
            existing[row[0]] = row
    if (
        digest(existing.values()) != first["ledger_sha256"]
        or len(existing) != first["unique_blobs"]
        or sum(r[1] for r in existing.values()) != first["total_bytes"]
    ):
        raise ValueError("invalid prior inventory")
    trees, roots, all_ids = read_trees(repo, now)
    print("trees and ids", len(trees), len(all_ids), flush=True)
    fresh = all_ids - existing.keys()
    added = new_objects(repo, folder, fresh)
    combined = {k: existing[k] for k in all_ids - fresh}
    combined.update({r[0]: r for r in added})
    f = folder / (heads.stem + "-new.json")
    if f.exists():
        if json.loads(f.read_text()) != sorted(added):
            raise ValueError("changed data")
    else:
        with f.open("x") as out:
            print(json.dumps(sorted(added)), file=out)
    changes = {}
    for name, c in changed.items():
        ptr = roots[c]
        changes[name] = dict(
            commit=c, prior=before.get(name), root=ptr.decode(), **trees[ptr]
        )
    data = {
        "main": now["refs/heads/main"],
        "refs": len(now),
        "prior_refs": len(before),
        "input_sha256": sha(heads.read_bytes()),
        "prior": sha(BASE.read_bytes()),
        "commits": len(roots),
        "roots": len(set(roots.values())),
        "trees": len(trees),
        "blobs": len(all_ids),
        "bytes": sum(v[1] for v in combined.values()),
        "nul": sum(t[3] < 0 for t in combined.values()),
        "removed_refs": sorted(before.keys() - now.keys()),
        "surviving_blobs": len(combined) - len(added),
        "new_blobs": len(added),
        "new_bytes": sum(r[1] for r in added),
        "new_ledger": digest(added),
        "ledger": digest(combined.values()),
        "changes": changes,
        "code": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), Path(material.__file__), Path(inventory.__file__))
        },
    }
    print({k: v for k, v in data.items() if k != "changes"})
    with output.open("x") as out:
        print(json.dumps(data, indent=2, sort_keys=True), file=out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("repo", "folder", "batches", "old", "heads", "output"):
        p.add_argument(n, type=Path)
    run(**vars(p.parse_args()))
