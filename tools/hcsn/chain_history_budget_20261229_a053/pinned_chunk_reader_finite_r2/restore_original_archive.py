#!/usr/bin/env python3
"""Restore the fixed evidence ZIP as data; never extract or execute its content."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

PARTS_MANIFEST_SHA256 = "6b32ed3c1a613e8f59a9b7b9d873172d80d3975e5c44cf2ab34c3b3640762a45"
ARCHIVE_SHA256 = "42cf54d0960ebd918634bbd31b49e9b180ad136934f5c0c8f0d66891fef6894c"
ARCHIVE_BYTES = 291730
ARCHIVE_MEMBERS = 136
ARCHIVE_UNCOMPRESSED_BYTES = 936165
MEMBER_MANIFEST_SHA256 = "3e051962e7747a0cd98703a72c6c2bcad8e865de008debb7d223973d81c6ff52"
PART_NAMES = ("part-000.b64", "part-001.b64", "part-002.b64")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(body):
    return hashlib.sha256(body).hexdigest()

def bounded_regular(path, maximum):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode), "input is not a regular file")
        require(0 <= before.st_size <= maximum, "input size exceeds bound")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            body = stream.read(maximum + 1)
        after = os.fstat(fd)
        identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        require(identity(before) == identity(after), "input changed while read")
        require(len(body) == before.st_size, "input length mismatch")
        return body
    finally:
        os.close(fd)

def restore(output):
    archive_dir = Path(__file__).resolve().parent / "archive"
    raw = bounded_regular(archive_dir / "ARCHIVE_PARTS.json", 16384)
    require(sha(raw) == PARTS_MANIFEST_SHA256, "parts manifest identity mismatch")
    manifest = json.loads(raw)
    require(tuple(p["path"] for p in manifest["parts"]) == PART_NAMES, "part names")
    encoded = []
    for item in manifest["parts"]:
        body = bounded_regular(archive_dir / item["path"], 196608)
        require(len(body) == item["bytes"], "part length mismatch")
        require(sha(body) == item["sha256"], "part identity mismatch")
        require(body.endswith(b"\n") and b"\n" not in body[:-1], "part line ending")
        require(len(body) - 1 == item["base64_chars"], "base64 length mismatch")
        encoded.append(body[:-1])
    payload = base64.b64decode(b"".join(encoded), validate=True)
    require(len(payload) == ARCHIVE_BYTES, "archive length mismatch")
    require(sha(payload) == ARCHIVE_SHA256, "archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        require(len(names) == ARCHIVE_MEMBERS and len(set(names)) == len(names),
                "archive member count or duplicate name")
        require(sum(info.file_size for info in infos) == ARCHIVE_UNCOMPRESSED_BYTES,
                "uncompressed length mismatch")
        require(archive.testzip() is None, "archive CRC failure")
        member_manifest = archive.read("COMPLETE_ACTUAL_MANIFEST_R2.json")
        require(sha(member_manifest) == MEMBER_MANIFEST_SHA256, "member manifest identity")
        records = json.loads(member_manifest)["files"]
        require(len(records) == 135, "member manifest count")
        require({r["path"] for r in records} | {"COMPLETE_ACTUAL_MANIFEST_R2.json"} == set(names),
                "archive member set mismatch")
        for record in records:
            body = archive.read(record["path"])
            require(len(body) == record["bytes"] and sha(body) == record["sha256"],
                    "archive member identity mismatch: " + record["path"])
    with Path(output).open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"status": "restored_and_verified_data_only", "output": str(output),
                      "bytes": len(payload), "sha256": sha(payload),
                      "members": ARCHIVE_MEMBERS, "candidate_executions": 0}))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True,
                        help="New ZIP path; an existing file is never overwritten.")
    args = parser.parse_args()
    restore(args.output)
