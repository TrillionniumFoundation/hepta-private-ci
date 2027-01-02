"""Rebuild the pinned Git tree identities from the complete saved metadata index."""
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def git_object(kind, body):
    return hashlib.sha1(kind.encode() + b" " + str(len(body)).encode() + b"\0" + body).hexdigest()


def main():
    audit = json.loads((ROOT / "TREE_AUDIT.json").read_bytes())
    raw = gzip.decompress((ROOT / "TREE_INDEX.jsonl.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == audit["index_uncompressed_sha256"]
    rows = [json.loads(line) for line in raw.splitlines()]
    by_path = {r["path"]: r for r in rows}
    assert len(by_path) == len(rows) == audit["entries"]
    children = {"": []}
    for row in rows:
        parent, _, name = row["path"].rpartition("/")
        children.setdefault(parent, []).append((name, row))
        if row["type"] == "tree":
            children.setdefault(row["path"], [])
    for directory, entries in children.items():
        entries.sort(key=lambda item: (item[0] + ("/" if item[1]["type"] == "tree" else "")).encode())
        payload = b"".join(
            row["mode"].lstrip("0").encode() + b" " + name.encode() + b"\0" + bytes.fromhex(row["sha"])
            for name, row in entries
        )
        expected = audit["root_tree"] if not directory else by_path[directory]["sha"]
        assert git_object("tree", payload) == expected, directory
    branch_raw = gzip.decompress((ROOT / "BRANCH_INDEX.jsonl.gz").read_bytes())
    assert hashlib.sha256(branch_raw).hexdigest() == audit["branch_index_uncompressed_sha256"]
    branches = [json.loads(line) for line in branch_raw.splitlines()]
    assert len(branches) == audit["branch_records"]
    assert len(children) == audit["tree_paths_verified"]
    print(json.dumps({
        "passed": True, "commit": audit["commit"], "entries": len(rows),
        "tree_paths": len(children), "branches_observed": len(branches),
        "branch_read_atomic": False, "blob_contents_verified_by_this_program": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
