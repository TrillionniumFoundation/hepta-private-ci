#!/usr/bin/env python3
"""Read-only verification of standalone restoration execution evidence."""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

def digest(data):
    return hashlib.sha256(data).hexdigest()

def relative(name):
    p = PurePosixPath(name)
    if not p.parts or p.is_absolute() or ".." in p.parts or "\\" in name:
        raise ValueError("Unsafe path: " + name)
    return p

def checked(root, record):
    p = root / relative(record["path"])
    if p.is_symlink() or not p.is_file():
        raise ValueError("Expected regular evidence file: " + record["path"])
    data = p.read_bytes()
    if len(data) != record["bytes"] or digest(data) != record["sha256"]:
        raise ValueError("Evidence file differs: " + record["path"])
    if len(data) > 512000:
        raise ValueError("Physical evidence file exceeds unchanged blob policy")
    return data

def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "MANIFEST.json").read_text())
    members = []
    for part in manifest["member_indexes"]:
        members.extend(json.loads(checked(root, part)))
    expected = {item["path"]: item for item in members}
    if len(expected) != len(members) or len(members) != manifest["member_count"]:
        raise ValueError("Duplicate or inconsistent member inventory")
    for name in expected:
        relative(name)
    excluded = []
    for part in manifest["excluded_indexes"]:
        excluded.extend(json.loads(checked(root, part)))
    if len(excluded) != manifest["excluded_count"]:
        raise ValueError("Excluded artifact inventory differs")
    compressed = b"".join(checked(root, part) for part in manifest["payload"]["chunks"])
    if len(compressed) != manifest["payload"]["bytes"] or digest(compressed) != manifest["payload"]["sha256"]:
        raise ValueError("Compressed payload differs")
    verified = set()
    raw_bytes = 0
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as gz:
        with tarfile.open(fileobj=gz, mode="r|") as archive:
            for item in archive:
                relative(item.name)
                if not item.isfile() or item.name not in expected or item.name in verified:
                    raise ValueError("Unexpected, duplicate, or nonregular archive member")
                record = expected[item.name]
                if item.size != record["bytes"]:
                    raise ValueError("Member size differs: " + item.name)
                reader = archive.extractfile(item)
                h = hashlib.sha256()
                size = 0
                while True:
                    block = reader.read(1048576)
                    if not block:
                        break
                    h.update(block)
                    size += len(block)
                if size != record["bytes"] or h.hexdigest() != record["sha256"]:
                    raise ValueError("Member content differs: " + item.name)
                verified.add(item.name)
                raw_bytes += size
    if verified != set(expected) or raw_bytes != manifest["raw_member_bytes"]:
        raise ValueError("Missing or inconsistent members")
    for item in manifest["readable_receipts"] + manifest["supporting_files"]:
        checked(root, item)
    print(json.dumps({"status": "passed", "verified_members": len(verified),
                      "excluded_artifacts_hashed": len(excluded),
                      "raw_member_bytes": raw_bytes,
                      "payload_sha256": manifest["payload"]["sha256"],
                      "executed_source": manifest["executed_source"],
                      "integrated_source": manifest["integrated_source"]}, sort_keys=True))

if __name__ == "__main__":
    main()
