"""Rebuild a later tree from the read base manifest and exact changed blobs."""

from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audit_repository import TERMS


def object_hash(kind, value):
    return hashlib.sha1(kind.encode() + b" " + str(len(value)).encode()
                        + b"\0" + value).hexdigest()


def tree_hash(rows):
    root = {}
    for row in rows:
        cursor = root
        names = row["path"].split("/")
        for name in names[:-1]:
            cursor = cursor.setdefault(name, {})
        cursor[names[-1]] = (row["mode"], row["git_object"])

    def digest(node):
        elements = []
        for name, value in node.items():
            folder = isinstance(value, dict)
            mode, sha = ("40000", digest(value)) if folder else value
            key = name.encode() + (b"/" if folder else b"")
            entry = mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(sha)
            elements.append((key, entry))
        return object_hash("tree", b"".join(v for _, v in sorted(elements)))

    return digest(root)


def main():
    audit = ROOT / "audit"
    destination = audit / "main_delta_c88fb902"
    compare = json.loads((destination / "compare.json").read_text())
    original = json.loads((audit / "inventory.json").read_text())
    with gzip.open(audit / "main_tree_manifest.csv.gz", "rt") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        rows = list(reader)
    assert compare["base_commit"]["sha"] == original["base_commit"]
    assert compare["merge_base_commit"]["sha"] == original["base_commit"]
    assert compare["behind_by"] == 0 and compare["total_commits"] == 9
    assert len(compare["files"]) == 2
    base_tree = tree_hash(rows)
    assert base_tree == compare["base_commit"]["commit"]["tree"]["sha"]
    positions = {row["path"]: index for index, row in enumerate(rows)}
    changed = []
    for item in compare["files"]:
        assert item["status"] == "modified"
        assert item["filename"].startswith("codex-rs/hepta-memory-retrieval/src/engram")
        data = (destination / Path(item["filename"]).name).read_bytes()
        assert object_hash("blob", data) == item["sha"]
        data.decode("utf-8")
        assert b"\0" not in data
        labels = [key for key, pattern in TERMS.items() if re.search(pattern, data, re.I)]
        index = positions[item["filename"]]
        before = dict(rows[index])
        rows[index] = dict(before, git_object=item["sha"], bytes=str(len(data)),
                           sha256=hashlib.sha256(data).hexdigest(), utf8_text="1",
                           screen_labels=";".join(labels))
        changed.append({"path": item["filename"], "before": before,
                        "after": rows[index], "semantic_review": "read diff and changed logic"})
    expected_tree = compare["commits"][-1]["commit"]["tree"]["sha"]
    actual_tree = tree_hash(rows)
    assert actual_tree == expected_tree
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, columns)
    writer.writeheader()
    writer.writerows(rows)
    manifest = output.getvalue().encode()
    target = destination / "main_tree_manifest.csv.gz"
    target.write_bytes(gzip.compress(manifest, mtime=0))
    distinct = {row["git_object"]: int(row["bytes"]) for row in rows}
    labels = Counter(label for row in rows for label in row["screen_labels"].split(";") if label)
    summary = {
        "schema": "hepta-main-incremental-audit-v1",
        "base_commit": original["base_commit"],
        "later_main_commit": compare["commits"][-1]["sha"],
        "base_tree_sha": base_tree, "later_tree_sha": actual_tree,
        "exact_full_tree_reconstruction": True,
        "commits_added": compare["total_commits"], "changed_paths": changed,
        "tracked_entries": len(rows), "distinct_blobs_in_later_tree": len(distinct),
        "distinct_blob_bytes_in_later_tree": sum(distinct.values()),
        "utf8_text_paths": sum(row["utf8_text"] == "1" for row in rows),
        "matched_paths_by_term": dict(sorted(labels.items())),
        "new_blob_bytes_read": sum(int(item["after"]["bytes"]) for item in changed),
        "manifest_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "manifest_uncompressed_sha256": hashlib.sha256(manifest).hexdigest(),
        "scope": "Base blobs previously read; both changed blobs fetched, hashed and reviewed. "
                 "Unchanged paths bound by exact reconstruction of the later Git tree.",
        "rust_tests_executed_in_this_delta_review": False,
    }
    (destination / "inventory.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "changed_paths"}, indent=2))


if __name__ == "__main__":
    main()
