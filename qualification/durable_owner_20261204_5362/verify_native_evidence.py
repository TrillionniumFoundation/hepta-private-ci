#!/usr/bin/env python3
"""Verify every native evidence byte; optionally extract to a new directory."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--extract-to", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / "native_evidence_manifest.json").read_bytes())
parts = []
for part in manifest["parts"]:
    data = (root / part["name"]).read_bytes()
    if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
        raise SystemExit(f"evidence part mismatch: {part['name']}")
    parts.append(data)
archive = b"".join(parts)
if len(archive) != manifest["archive_bytes"] or hashlib.sha256(archive).hexdigest() != manifest["archive_sha256"]:
    raise SystemExit("complete archive identity mismatch")
expected = manifest["members"]
verified = {}
with tarfile.open(fileobj=io.BytesIO(archive), mode="r:xz") as bundle:
    for member in bundle.getmembers():
        path = PurePosixPath(member.name)
        if not member.isfile() or path.is_absolute() or ".." in path.parts or member.name in verified:
            raise SystemExit(f"unsafe or repeated member: {member.name}")
        stream = bundle.extractfile(member)
        if stream is None:
            raise SystemExit("missing regular member")
        data = stream.read()
        identity = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if expected.get(member.name) != identity:
            raise SystemExit(f"member identity mismatch: {member.name}")
        verified[member.name] = data
if set(verified) != set(expected):
    raise SystemExit("archive member set differs")
if args.extract_to:
    args.extract_to.mkdir(parents=True, exist_ok=False)
    for name, data in verified.items():
        target = args.extract_to / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
print(json.dumps({"verified_members": len(verified), "archive_bytes": len(archive), "archive_sha256": manifest["archive_sha256"], "extracted": str(args.extract_to) if args.extract_to else None}))
