"""Verify complete native parts and restore opaque originals without decoding media."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
from execution_binding import MAX_FILE, checked_json, identity, relative, verify_files


def restore(parts_root, index_path, index_sha256, output):
    root = Path(parts_root)
    index = checked_json(index_path, index_sha256)
    if (index["format"] != "USTAR" or index["compression"] != "none"
            or len(index["parts"]) != 20 or index["archive_bytes"] > 80 << 20
            or index["members"] > 6000 or index["raw_bytes"] > 72 << 20):
        raise ValueError("Complete bounded original-journal index required")
    pieces, names = [], set()
    for row in index["parts"]:
        name = row["name"]
        if Path(name).name != name or name in names or not 0 <= row["bytes"] <= MAX_FILE:
            raise ValueError("Exact ordered unique native part names required")
        names.add(name)
        path = root/name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Regular original native artifact part required")
        raw = path.read_bytes()
        if identity(raw) != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("Original native artifact part differs")
        pieces.append(raw)
    raw = b"".join(pieces)
    if identity(raw) != {"bytes": index["archive_bytes"], "sha256": index["archive_sha256"]}:
        raise ValueError("Complete original archive identity differs")
    destination = Path(output)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    records, total = {}, 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive:
            name = member.name
            path = relative(name)
            if (not member.isfile() or name in records or len(name.encode("ascii")) > 160
                    or not 0 <= member.size <= MAX_FILE or len(records) >= 6000):
                raise ValueError("Bounded original regular USTAR record required")
            content = archive.extractfile(member).read()
            total += len(content)
            if len(content) != member.size or total > 72 << 20:
                raise ValueError("Complete original record extent differs")
            target = destination/path
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
            records[name] = identity(content)
    if (len(records) != index["members"] or total != index["raw_bytes"]
            or records.get("FILE_MANIFEST.json") != index["source_file_manifest"]):
        raise ValueError("Complete native original membership differs")
    manifest = json.loads((destination/"FILE_MANIFEST.json").read_bytes())
    if set(records) != set(manifest["files"]) | {"FILE_MANIFEST.json"}:
        raise ValueError("No omitted or extra original records")
    verify_files(destination, manifest["files"])
    if index["failure_prefix"] != ("FAILURE.json" in manifest["files"]):
        raise ValueError("Failure-prefix identity differs")
    return {"complete_original_archive_restored": True, "files": len(records), "bytes": total,
        "file_manifest": records["FILE_MANIFEST.json"], "failure_prefix": index["failure_prefix"],
        "scientific_media_decodes": 0, "partial_archive_admitted": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("parts-root", "index", "index-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.parts_root, args.index, args.index_sha256, args.output), sort_keys=True))
