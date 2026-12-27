"""Verify and restore bounded logical tar.xz or legacy addressed evidence."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from pathlib import PurePosixPath
import re
import tarfile


def restore(archive, expected_sha256, output):
    archive = Path(archive)
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha256:
            raise ValueError("archive SHA256 differs")
    with tarfile.open(archive, "r:*") as source:
        members = source.getmembers()
        if (len(members) > 513 or len({x.name for x in members}) != len(members)
                or any(not x.isfile() or x.size > 16 * 1024 * 1024 for x in members)
                or sum(x.size for x in members) > 64 * 1024 * 1024):
            raise ValueError("archive member shape or bound")
        values = {x.name: source.extractfile(x).read() for x in members}
    direct = "REPACK_MANIFEST.json" in values
    index_raw = values.pop("REPACK_MANIFEST.json" if direct else "INDEX.json")
    index = json.loads(index_raw)
    schema = "hepta.logical-evidence-tar-xz.v1" if direct else "hepta.content-addressed-evidence-archive.v1"
    if index["schema"] != schema:
        raise ValueError("unknown evidence archive schema")
    entries = index["files"]
    if len(entries) > 512 or len({x["path"] for x in entries}) != len(entries):
        raise ValueError("logical path count or duplication")
    required = set()
    for item in entries:
        relative = PurePosixPath(item["path"])
        if (relative.is_absolute() or not relative.parts or ".." in relative.parts
                or str(relative) != item["path"] or item["path"] == "ARCHIVE_INDEX.json"
                or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
            raise ValueError("invalid logical path or digest")
        name = item["path"] if direct else "blobs/" + item["sha256"]
        raw = values[name]
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("logical bytes differ from index")
        required.add(name)
    if set(values) != required or (not direct and len(values) != index["unique_blobs"]):
        raise ValueError("unreferenced or missing blob")
    if ((not direct and sum(map(len, values.values())) != index["unique_bytes"])
            or sum(x["bytes"] for x in entries) != index["logical_bytes"]):
        raise ValueError("byte accounting differs")
    root = Path(output)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    for item in entries:
        destination = root / item["path"]
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(values[item["path"] if direct else "blobs/" + item["sha256"]])
    with (root / "ARCHIVE_INDEX.json").open("xb") as stream:
        stream.write(index_raw)
    return {"archive_sha256": expected_sha256, "files_restored": len(entries),
            "stored_members": len(values), "format": schema, "logical_bytes": index["logical_bytes"],
            "output": str(root)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    print(json.dumps(restore(arguments.archive, arguments.sha256, arguments.output), sort_keys=True))
