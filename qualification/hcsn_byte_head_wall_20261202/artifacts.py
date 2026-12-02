"""Lossless, size-bounded packaging of raw measurements and training arrays."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(source, destination):
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "blobs").mkdir()
    records = []
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        if path.is_symlink():
            raise ValueError("source symlinks are forbidden")
        raw = path.read_bytes()
        encoding = "gzip" if path.suffix in (".json", ".log", ".so") else "identity"
        encoded = gzip.compress(raw, mtime=0) if encoding == "gzip" else raw
        identity = digest(encoded)
        parts = []
        for index, start in enumerate(range(0, max(1, len(encoded)), 900000)):
            part = encoded[start:start + 900000]
            name = f"blobs/{identity}.part{index:03d}.bin"
            target = destination / name
            if target.exists():
                if target.read_bytes() != part:
                    raise ValueError("encoded part identity collision")
            else:
                target.write_bytes(part)
            parts.append({"file": name, "bytes": len(part), "sha256": digest(part)})
        records.append({"path": str(path.relative_to(source)), "bytes": len(raw),
                        "sha256": digest(raw), "encoding": encoding,
                        "encoded_sha256": identity, "parts": parts})
    manifest = {"format": "hcsn-byte-wall-lossless-v1", "files": records,
                "original_bytes": sum(r["bytes"] for r in records)}
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"files": len(records), "original_bytes": manifest["original_bytes"],
                      "stored_bytes": sum(p.stat().st_size for p in destination.rglob("*") if p.is_file())}))


def restore(source, destination):
    destination.mkdir(parents=True, exist_ok=False)
    manifest = json.loads((source / "manifest.json").read_text())
    if manifest["format"] != "hcsn-byte-wall-lossless-v1":
        raise ValueError("unknown artifact encoding")
    for record in manifest["files"]:
        relative = PurePosixPath(record["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe decoded path")
        chunks = []
        for part in record["parts"]:
            relative_part = PurePosixPath(part["file"])
            if relative_part.is_absolute() or ".." in relative_part.parts:
                raise ValueError("unsafe encoded path")
            data = (source / relative_part).read_bytes()
            if len(data) != part["bytes"] or digest(data) != part["sha256"]:
                raise ValueError("encoded part integrity failure")
            chunks.append(data)
        encoded = b"".join(chunks)
        if digest(encoded) != record["encoded_sha256"]:
            raise ValueError("encoded file integrity failure")
        raw = gzip.decompress(encoded) if record["encoding"] == "gzip" else encoded
        if len(raw) != record["bytes"] or digest(raw) != record["sha256"]:
            raise ValueError("original file integrity failure")
        output = destination / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(raw)
    print(json.dumps({"restored_files": len(manifest["files"]), "all_sha256_match": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("pack", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    {"pack": pack, "restore": restore}[args.action](args.source, args.destination)
