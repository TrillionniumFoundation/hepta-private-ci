#!/usr/bin/env python3
"""Read-only Git tree reconstruction; no source execution or scientific tests."""
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "latest_03_inventory"
start = time.perf_counter_ns()
old_bytes = (BASE / "TREE.jsonl").read_bytes()
old_manifest = json.loads((BASE / "MANIFEST.json").read_bytes())
assert hashlib.sha256(old_bytes).hexdigest() == old_manifest["full_jsonl_sha256"]
queries = json.loads((ROOT / "TREE_QUERIES.json").read_bytes())
old = {r["path"]: r for r in map(json.loads, old_bytes.splitlines())}
current = dict(old)

def subtree_remove(path):
    for name in tuple(current):
        if name == path or name.startswith(path + "/"):
            del current[name]

for query in queries["direct"]:
    assert query["truncated"] is False
    root = query["path"]
    prefix = root + "/" if root else ""
    previous = {name[len(prefix):]: row for name, row in current.items()
                if name.startswith(prefix) and "/" not in name[len(prefix):]}
    wanted = {row["path"]: row for row in query["tree"]}
    for name in previous.keys() - wanted.keys():
        subtree_remove(prefix + name)
    for name, row in wanted.items():
        full = prefix + name
        if row["type"] != "tree" and full in current and current[full]["type"] == "tree":
            subtree_remove(full)
        current[full] = dict(row, path=full)

for query in queries["recursive"]:
    assert query["truncated"] is False
    prefix = query["path"] + "/"
    for name in tuple(current):
        if name.startswith(prefix):
            del current[name]
    for row in query["tree"]:
        current[prefix + row["path"]] = dict(row, path=prefix + row["path"])

children = defaultdict(list)
for row in current.values():
    parent, sep, name = row["path"].rpartition("/")
    children[parent].append((name, row))
checks = []
for parent, entries in children.items():
    expected = queries["root_tree"] if not parent else current[parent]["sha"]
    entries.sort(key=lambda value: value[0].encode("utf-8") + (b"/" if value[1]["type"] == "tree" else b""))
    payload = b"".join(
        format(int(row["mode"], 8), "o").encode("ascii") + b" " + name.encode("utf-8") +
        b"\0" + bytes.fromhex(row["sha"]) for name, row in entries
    )
    actual = hashlib.sha1(b"tree " + str(len(payload)).encode("ascii") + b"\0" + payload).hexdigest()
    if actual != expected:
        raise ValueError(f"Git tree hash mismatch: {parent}: {actual} != {expected}")
    checks.append({"path": parent, "sha": actual, "entries": len(entries), "match": True})

rows = sorted(current.values(), key=lambda value: value["path"].encode("utf-8"))
tree_bytes = b"".join((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8") for row in rows)
(ROOT / "TREE.jsonl").write_bytes(tree_bytes)
with (ROOT / "TREE.jsonl.gz").open("wb") as raw:
    with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as stream:
        stream.write(tree_bytes)
delta = []
for path in sorted(old.keys() | current.keys()):
    before, after = old.get(path), current.get(path)
    if before != after:
        delta.append({"path": path, "before": before, "after": after})
blob_delta = [row for row in delta if (row["after"] or row["before"])["type"] == "blob"]
manifest = {
    "schema": "hepta.full-recursive-inventory.v1", "commit": queries["target"],
    "root_tree": queries["root_tree"], "prior_commit": queries["base"],
    "entries": len(rows), "blob_files": sum(row["type"] == "blob" for row in rows),
    "tree_entries": sum(row["type"] == "tree" for row in rows),
    "logical_blob_bytes": sum(row.get("size", 0) for row in rows if row["type"] == "blob"),
    "gitlinks": sum(row["type"] == "commit" for row in rows),
    "unique_trees": len({item["sha"] for item in checks}),
    "tree_paths_verified": len(checks), "tree_hash_mismatches": 0,
    "query_count": len(queries["direct"]) + len(queries["recursive"]),
    "all_query_truncated_false": True,
    "delta_entries": len(delta), "delta_blob_entries": len(blob_delta),
    "full_jsonl_bytes": len(tree_bytes), "full_jsonl_sha256": hashlib.sha256(tree_bytes).hexdigest(),
    "gzip_bytes": (ROOT / "TREE.jsonl.gz").stat().st_size,
    "gzip_sha256": hashlib.sha256((ROOT / "TREE.jsonl.gz").read_bytes()).hexdigest(),
    "reconstruction_wall_ns": time.perf_counter_ns() - start,
    "full_source_contents_read": False, "scientific_execution": 0,
}
for name, body in [("MANIFEST.json", manifest), ("DELTA_FROM_03.json", delta), ("TREE_HASH_PROOF.json", checks)]:
    (ROOT / name).write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"manifest": manifest, "production_blob_delta": [
    row for row in blob_delta if row["path"].startswith("codex-rs/")],
    "nonresearch_noncode_blob_delta": [
        row for row in blob_delta if not row["path"].startswith(("codex-rs/", "research/"))]}, ensure_ascii=False))
