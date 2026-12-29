"""Restore exact retained artifact bytes from bounded Git-friendly parts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile


def restore(manifest_path, output):
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema") != "hepta.original-artifact-byte-parts.v1":
        raise ValueError("unsupported artifact parts schema")
    total = manifest["original_bytes"]
    if type(total) is not int or not 0 < total <= 33554432:
        raise ValueError("invalid total artifact size")
    assembled = bytearray()
    if not 0 < len(manifest["parts"]) <= 128:
        raise ValueError("invalid part count")
    for part in manifest["parts"]:
        name = part["path"]
        if Path(name).name != name or name in (".", ".."):
            raise ValueError("part path must be a local filename")
        if part["offset"] != len(assembled):
            raise ValueError("part ordering or offset mismatch")
        data = (manifest_path.parent / name).read_bytes()
        if len(data) != part["bytes"] or len(data) > 393216:
            raise ValueError("part length mismatch")
        if hashlib.sha256(data).hexdigest() != part["sha256"]:
            raise ValueError("part identity mismatch")
        assembled.extend(data)
    if len(assembled) != total:
        raise ValueError("assembled length mismatch")
    digest = hashlib.sha256(assembled).hexdigest()
    if digest != manifest["original_sha256"]:
        raise ValueError("assembled artifact identity mismatch")
    if output.exists():
        if output.read_bytes() != assembled:
            raise FileExistsError("existing output differs from retained original")
        return dict(bytes=total, sha256=digest, existing_identical=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(assembled)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return dict(bytes=total, sha256=digest, existing_identical=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.manifest, args.output), sort_keys=True))


if __name__ == "__main__":
    main()
