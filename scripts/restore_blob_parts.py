#!/usr/bin/env python3
"""Verify and optionally restore an artifact stored as bounded, ordered pieces."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

MAX_PART_BYTES = 500_000
MAX_MANIFEST_BYTES = 512_000
SCHEMA = "hepta.blob-parts.v1"


def restore(manifest_path: Path, output: Path | None = None) -> dict:
    with manifest_path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("manifest exceeds its size bound")
    manifest = json.loads(raw)
    if manifest["schema"] != SCHEMA or manifest["chunkBytes"] != MAX_PART_BYTES:
        raise ValueError("unsupported artifact-parts format")
    artifact = manifest["artifact"]
    if type(artifact["bytes"]) is not int or artifact["bytes"] < 0:
        raise ValueError("invalid artifact byte count")
    for key, width in (("sha256", 64), ("gitBlob", 40)):
        if not re.fullmatch(r"[0-9a-f]{" + str(width) + r"}", artifact[key]):
            raise ValueError(f"invalid artifact {key}")
    parts = manifest["parts"]
    if not isinstance(parts, list) or not parts:
        raise ValueError("artifact has no ordered pieces")
    digest = hashlib.sha256()
    git_blob = hashlib.sha1(
        f"blob {artifact['bytes']}\0".encode(), usedforsecurity=False
    )
    total = 0
    temporary = None
    destination = None
    try:
        if output is not None:
            temporary = tempfile.NamedTemporaryFile(
                prefix=".hepta-restore-", dir=output.parent, delete=False
            )
            destination = Path(temporary.name)
        for index, part in enumerate(parts):
            name = f"part-{index:05d}.bin"
            if part["path"] != name:
                raise ValueError("piece order or relative filename differs")
            size = part["bytes"]
            if type(size) is not int or not 0 < size <= MAX_PART_BYTES:
                raise ValueError(f"invalid piece byte count: {name}")
            if index + 1 < len(parts) and size != MAX_PART_BYTES:
                raise ValueError(f"nonfinal piece is short: {name}")
            if not re.fullmatch(r"[0-9a-f]{64}", part["sha256"]):
                raise ValueError(f"invalid piece digest: {name}")
            piece = manifest_path.parent / name
            if piece.is_symlink():
                raise ValueError(f"piece must be a regular file: {name}")
            with piece.open("rb") as stream:
                data = stream.read(MAX_PART_BYTES + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != part["sha256"]:
                raise ValueError(f"piece size or digest differs: {name}")
            total += len(data)
            if total > artifact["bytes"]:
                raise ValueError("pieces exceed the artifact byte count")
            digest.update(data)
            git_blob.update(data)
            if temporary is not None:
                temporary.write(data)
        if (
            total != artifact["bytes"]
            or digest.hexdigest() != artifact["sha256"]
            or git_blob.hexdigest() != artifact["gitBlob"]
        ):
            raise ValueError("complete artifact size or digest differs")
        if temporary is not None:
            temporary.flush()
            os.fsync(temporary.fileno())
            temporary.close()
            # Linking a fully verified temporary file publishes without replacing
            # an existing destination. Both paths are on the same filesystem.
            os.link(destination, output)
        return {
            "bytes": total,
            "sha256": digest.hexdigest(),
            "gitBlob": git_blob.hexdigest(),
            "parts": len(parts),
            "output": str(output) if output is not None else None,
        }
    finally:
        if temporary is not None:
            temporary.close()
        if destination is not None:
            destination.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        help="Create this file only after verification; never replace an existing file.",
    )
    args = parser.parse_args()
    try:
        result = restore(args.manifest, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Artifact restoration failed: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
