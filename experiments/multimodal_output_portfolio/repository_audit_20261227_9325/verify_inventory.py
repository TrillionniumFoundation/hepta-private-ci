"""Verify the recovered complete leaf inventory against a pinned Git tree."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

EXPECTED_HEAD = "c185339f0bdc1cfcd72ea3b63c2d217d32781984"
EXPECTED_TREE = "67f29caa9bab38a5d2f8c568d3133c9002a07f02"


def tree_oid(entries):
    encoded = []
    for name, value in entries.items():
        if isinstance(value, tuple):
            mode, oid = value
            key = name.encode("utf-8")
        else:
            mode, oid = "40000", tree_oid(value)
            key = name.encode("utf-8") + b"/"
        body = mode.encode("ascii") + b" " + name.encode("utf-8")
        encoded.append((key, body + b"\0" + bytes.fromhex(oid)))
    payload = b"".join(body for _, body in sorted(encoded))
    header = b"tree " + str(len(payload)).encode("ascii") + b"\0"
    return hashlib.sha1(header + payload).hexdigest()


def verify(path):
    raw = path.read_bytes()
    inventory = json.loads(gzip.decompress(raw))
    summary = inventory["summary"]
    assert summary["head"] == EXPECTED_HEAD
    files = inventory["files"]
    assert len(files) == summary["file_count"] == 21858
    root = {}
    seen = set()
    for row in files:
        name = row["path"]
        parts = name.split("/")
        assert all(p not in ("", ".", "..") and "\0" not in p for p in parts)
        assert name not in seen
        seen.add(name)
        assert row["type"] in ("blob", "commit")
        mode = row["mode"].lstrip("0")
        assert mode in ("100644", "100755", "120000", "160000")
        assert len(bytes.fromhex(row["sha"])) == 20
        node = root
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            assert isinstance(node, dict)
        assert parts[-1] not in node
        node[parts[-1]] = (mode, row["sha"])
    rebuilt = tree_oid(root)
    assert rebuilt == EXPECTED_TREE
    return {
        "schema": "hepta.recovered.inventory.readback.v1",
        "head": EXPECTED_HEAD,
        "files": len(files),
        "rebuilt_tree": rebuilt,
        "matches_pinned_root": True,
        "gzip_sha256": hashlib.sha256(raw).hexdigest(),
        "gzip_git_blob": hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest(),
        "scope": "Path/mode/blob completeness, not semantic correctness.",
        "implementation": "New recovery verifier; not the lost original script.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = verify(args.inventory)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(rendered)
    print(rendered, end="")
