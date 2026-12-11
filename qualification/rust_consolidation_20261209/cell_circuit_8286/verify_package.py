#!/usr/bin/env python3
"""Verify the Cell circuit execution evidence without extracting or executing it."""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def safe_relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe evidence path")
    return path


def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "MANIFEST.json").read_text())
    stream = bytearray()
    for item in manifest["payload"]["chunks"]:
        path = root / safe_relative(item["path"])
        data = path.read_bytes()
        if len(data) != item["bytes"] or sha256(data) != item["sha256"]:
            raise ValueError("Payload chunk differs: " + item["path"])
        stream.extend(data)
    if sha256(stream) != manifest["payload"]["sha256"]:
        raise ValueError("Compressed stream differs")
    expected = {item["path"]: item for item in manifest["members"]}
    if len(expected) != len(manifest["members"]):
        raise ValueError("Duplicate manifest members")
    verified = set()
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(stream)), mode="r:") as archive:
        for item in archive:
            safe_relative(item.name)
            if not item.isfile() or item.name in verified or item.name not in expected:
                raise ValueError("Unexpected archive member")
            data = archive.extractfile(item).read()
            record = expected[item.name]
            if len(data) != record["bytes"] or sha256(data) != record["sha256"]:
                raise ValueError("Evidence differs: " + item.name)
            verified.add(item.name)
    if verified != set(expected):
        raise ValueError("Missing evidence members")
    for item in manifest["readable_receipts"]:
        data = (root / safe_relative(item["path"])).read_bytes()
        if len(data) != item["bytes"] or sha256(data) != item["sha256"]:
            raise ValueError("Readable receipt differs")
    print(json.dumps({"status": "passed", "verified_members": len(verified),
                      "payload_sha256": sha256(stream),
                      "candidate": manifest["candidate"]}))


if __name__ == "__main__":
    main()
