#!/usr/bin/env python3
"""Pack exact result bytes; restore never overwrites changed local attempts."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = ("RISK_RESULTS.json", "COST_RESULTS.json")
MANIFEST = ROOT / "RESULT_ARCHIVES.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack_checked(path, record):
    if digest(path.read_bytes()) != record["archive_sha256"]:
        raise ValueError(f"archive hash mismatch: {path.name}")
    with gzip.open(path, "rb") as stream:
        raw = stream.read(8 * 1024 * 1024 + 1)
    if len(raw) != record["original_bytes"] or digest(raw) != record["original_sha256"]:
        raise ValueError(f"original-byte hash or size mismatch: {path.name}")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("pack", "restore", "verify"))
    operation = parser.parse_args().operation
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"schema": "hepta.research.lossless-result-archives.v1", "files": {}}
    pending = []
    for name in NAMES:
        source, archive = ROOT / name, ROOT / (name + ".gz")
        old = manifest["files"].get(name)
        if operation == "pack":
            raw = source.read_bytes()
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError(f"result exceeds bounded archive profile: {name}")
            current = json.loads(raw)
            if old:
                previous = json.loads(unpack_checked(archive, old))
                attempts = previous["attempts"]
                if current.get("schema") != previous.get("schema") or current.get("attempts", [])[:len(attempts)] != attempts:
                    raise ValueError(f"packing would alter earlier attempts: {name}")
            compressed = gzip.compress(raw, compresslevel=9, mtime=0)
            if len(compressed) > 512000:
                raise ValueError(f"archive exceeds repository size policy; retain results and use a reviewed artifact location: {name}")
            if gzip.decompress(compressed) != raw:
                raise ValueError(f"lossless round trip failed: {name}")
            manifest["files"][name] = dict(archive=archive.name, original_bytes=len(raw), original_sha256=digest(raw), archive_bytes=len(compressed), archive_sha256=digest(compressed), attempt_count=len(current["attempts"]), serialization="exact original UTF-8 bytes; no JSON reformatting")
            pending.append((archive, compressed))
        else:
            if old is None:
                raise ValueError(f"missing manifest entry: {name}")
            raw = unpack_checked(archive, old)
            if operation == "restore":
                if source.exists() and source.read_bytes() != raw:
                    raise ValueError(f"refusing to overwrite changed local results: {name}")
                if not source.exists():
                    pending.append((source, raw))
    # Validate both records before writing either one.
    for path, content in pending:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(path)
    if operation == "pack":
        temporary = MANIFEST.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        temporary.replace(MANIFEST)
    print(json.dumps(dict(operation=operation, files=len(NAMES), status="PASS", written_files=len(pending))))


if __name__ == "__main__":
    main()
