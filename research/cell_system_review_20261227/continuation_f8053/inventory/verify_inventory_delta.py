"""Extend a complete Git-tree census using changed subtrees and verify every tree."""
from pathlib import Path
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "SOURCE_TREE_52232.json.gz"
baseline = json.loads(gzip.decompress(BASE.read_bytes()))
delta = json.loads((ROOT / "TREE_DELTA_INPUT.json").read_text())
entries = {r[0]: r for r in baseline}
assert len(entries) == len(baseline)
allowed = {"": {"research", "tools"}, "research": {"hcsn_foundation_20261227"},
           "tools": {"hcsn"}, "tools/hcsn": {"foundation_20261227"}}

def children(path, mapping):
    prefix = path + "/" if path else ""
    return {p[len(prefix):]: [p[len(prefix):], *r[1:]]
            for p, r in mapping.items()
            if p.startswith(prefix) and "/" not in p[len(prefix):]}

unchanged_sibling_checks = 0
for response in delta["responses"]:
    assert response["truncated"] is False
    path = response["path"]
    if response["recursive"]:
        continue
    before = children(path, entries)
    after = {r[0]: r for r in response["tree"]}
    assert len(after) == len(response["tree"])
    for name in set(before) | set(after):
        if name not in allowed[path]:
            assert before.get(name) == after.get(name), (path, name)
            unchanged_sibling_checks += 1
    prefix = path + "/" if path else ""
    for name in set(before) - set(after):
        entries.pop(prefix + name)
    for name, row in after.items():
        entries[prefix + name] = [prefix + name, *row[1:]]

for response in delta["responses"]:
    if not response["recursive"]:
        continue
    path = response["path"]
    for key in list(entries):
        if key.startswith(path + "/"):
            del entries[key]
    for row in response["tree"]:
        key = path + "/" + row[0]
        assert key not in entries
        entries[key] = [key, *row[1:]]

directories = {"": delta["root_tree"]}
directories.update({p: r[3] for p, r in entries.items() if r[2] == "tree"})
by_parent = {p: [] for p in directories}
for path, row in entries.items():
    parent, _, name = path.rpartition("/")
    assert parent in by_parent, (path, parent)
    by_parent[parent].append((name, row))

verified = 0
for path, rows in by_parent.items():
    rows.sort(key=lambda nr: nr[0].encode() + (b"/" if nr[1][2] == "tree" else b""))
    payload = b"".join((row[1].lstrip("0") + " " + name).encode() + b"\0" + bytes.fromhex(row[3])
                       for name, row in rows)
    actual = hashlib.sha1(b"tree " + str(len(payload)).encode() + b"\0" + payload).hexdigest()
    assert actual == directories[path], (path, actual, directories[path])
    verified += 1

out = [entries[p] for p in sorted(entries)]
raw = json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()
compressed = gzip.compress(raw, compresslevel=9, mtime=0)
(ROOT / "SOURCE_TREE_16ec62.json.gz").write_bytes(compressed)
before_files = {r[0]: r for r in baseline if r[2] != "tree"}
after_files = {r[0]: r for r in out if r[2] != "tree"}
summary = {
    "schema": "hepta.repository.inventory.verified-delta.v1",
    "base_main": "52232ed6968dfb1ab94af122ea11f635ae7b2725",
    "observed_main": delta["head"], "root_tree": delta["root_tree"],
    "all_responses_untruncated": True, "all_tree_objects_match": True,
    "verified_tree_objects_including_root": verified,
    "unchanged_sibling_checks": unchanged_sibling_checks,
    "total_entries": len(out), "tracked_files": len(after_files),
    "trees": len(directories) - 1,
    "tracked_bytes": sum(r[4] or 0 for r in after_files.values()),
    "added_files": len(after_files.keys() - before_files.keys()),
    "deleted_files": len(before_files.keys() - after_files.keys()),
    "modified_files": sum(after_files[p] != before_files[p] for p in before_files.keys() & after_files.keys()),
    "source_tree_bytes": len(compressed),
    "source_tree_sha256": hashlib.sha256(compressed).hexdigest(),
    "semantic_scope": "Complete metadata census; selected exact-source semantic review, not all file bodies or all branch histories."
}
(ROOT / "INVENTORY_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
