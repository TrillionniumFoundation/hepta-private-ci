"""Verify sparse Git file changes against complete destination roots without reading bodies."""
from collections import defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys

from inventory_check import verify, require, inventory, local


def rebuild(files):
    content = defaultdict(list)
    for path, (mode, oid) in files.items():
        parent, _, name = path.rpartition("/")
        content[parent].append((name.encode(), mode, oid))
        while parent:
            parent = parent.rpartition("/")[0]
            content[parent]
    dirs = {}
    for parent in sorted(content, key=lambda p: len(p), reverse=True):
        raw = b"".join(m.lstrip("0").encode()+b" "+n+b"\0"+bytes.fromhex(o)
                       for n, m, o in sorted(content[parent],
                                            key=lambda row: row[0]+(b"/" if row[1]=="040000" else b"")))
        dirs[parent] = sha1(b"tree %d\0" % len(raw)+raw).hexdigest()
        if parent:
            folder, _, name = parent.rpartition("/")
            content[folder].append((name.encode(), "040000", dirs[parent]))
    rows = [(n, "040000", oid) for n, oid in dirs.items() if n]
    rows.extend((p, m, o) for p, (m, o) in files.items())
    return rows, dirs[""]


def delta(rows, source, dest, patch):
    previous, _ = verify(rows, source[1])
    files = previous.copy()
    touched = set()
    for p, m, o in patch:
        require(p not in touched, "duplicate patch path")
        touched.add(p)
        if m == "deleted":
            del files[p]
        else:
            files[p] = m, o
    result, root = rebuild(files)
    require(root == dest[1], "incremental root mismatch")
    updated, directories = verify(result, dest[1])
    actual = {p for p in files.keys() | previous.keys() if previous.get(p) != files.get(p)}
    require(actual == touched, "unused change")
    return result, dict(parent=source[0], current=inventory(updated, directories, dest),
                        added=len(files.keys()-previous.keys()), removed=len(previous.keys()-files.keys()),
                        changed=len(touched & files.keys() & previous.keys()),
                        tops=sorted({p.partition("/")[0] for p in touched}))


def join(rows, mapping):
    heads = {c for k, c, _ in rows}
    require(set(mapping) == heads and len(set(k for k, *_ in rows)) == len(rows), "head coverage")
    raw = "".join(f"{name} {sha} {mapping[sha][0]}\n" for name, sha, _ in sorted(rows)).encode()
    return dict(branches=len(rows), commits=len(heads), trees=len(set(v[0] for v in mapping.values())),
                sha256=sha256(raw).hexdigest())


if __name__ == "__main__":
    from inventory_check import SNAPSHOTS
    folder = Path(sys.argv[1])
    def read(n):
        return json.loads((folder/(n+".json")).read_bytes())
    rows = [v[:3] for v in read("tree0")]
    _, check = delta(rows, SNAPSHOTS["hepta-private-ci"][0],
                     ("1ff179725961c5d5ddff85e402868ece00ecab0e",
                      "59096d38b1a980eaaf6c9e7c0773d4f46a926bb8"), read("patch19"))
    print(json.dumps(dict(hepta=check, chain=join(read("refs1"), read("chain_tip_trees"))),
                     sort_keys=True, indent=2))
