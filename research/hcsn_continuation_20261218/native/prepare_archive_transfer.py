"""Create bounded UTF-8 transfer chunks from an already collected archive.

This optional transport helper performs no scientific execution. It preserves
the original artifact and binds every base64 chunk to its exact original bytes.
Use h.read_multiple_files in batches of three under its 256-KiB response cap.
Only retained output archives within the frozen 9-MiB budget are supported;
this helper is not a dataset-input route or a way to change runtime limits.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re


RAW_CHUNK_BYTES = 45000
MAX_ARCHIVE_BYTES = 9 * 1048576


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(source, expected_sha256, destination):
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("An exact collected artifact SHA256 is required")
    if source.is_symlink() or not source.is_file():
        raise ValueError("The collected source must be a regular file")
    if not 0 < source.stat().st_size <= MAX_ARCHIVE_BYTES:
        raise ValueError("This helper is bounded to nonempty output archives up to 9 MiB")
    data = source.read_bytes()
    if len(data) > MAX_ARCHIVE_BYTES or digest(data) != expected_sha256:
        raise ValueError("Collected source size or full SHA256 changed")
    chunks, encoded = [], []
    for index, offset in enumerate(range(0, len(data), RAW_CHUNK_BYTES)):
        raw = data[offset:offset + RAW_CHUNK_BYTES]
        text = base64.b64encode(raw)
        name = f"chunk_{index:04d}.b64"
        chunks.append({"name": name, "offset": offset, "raw_bytes": len(raw),
                       "raw_sha256": digest(raw), "text_bytes": len(text),
                       "text_sha256": digest(text)})
        encoded.append(text)
    manifest = {"schema": "hcsn.collected-archive-transfer.v1",
                "source_name": source.name, "source_bytes": len(data),
                "source_sha256": expected_sha256,
                "raw_chunk_bytes": RAW_CHUNK_BYTES,
                "recommended_batch_files": 3, "max_file_bytes": 65536,
                "max_response_bytes": 262144, "chunks": chunks,
                "scientific_execution": False, "source_modified": False}
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
    if destination.exists():
        if destination.is_symlink() or not destination.is_dir():
            raise ValueError("Transfer destination is not a regular directory")
        expected = {row["name"] for row in chunks} | {"manifest.json"}
        if {p.name for p in destination.iterdir()} != expected:
            raise ValueError("Retain incomplete destinations under their original identity")
        if (destination / "manifest.json").is_symlink():
            raise ValueError("The transfer manifest must be a regular file")
        if (destination / "manifest.json").read_bytes() != manifest_bytes:
            raise ValueError("Existing transfer manifest has a different identity")
        for row, text in zip(chunks, encoded):
            path = destination / row["name"]
            if path.is_symlink() or not path.is_file() or path.read_bytes() != text:
                raise ValueError("Existing transfer chunk differs from its original identity")
    else:
        destination.mkdir(parents=True, exist_ok=False)
        for row, text in zip(chunks, encoded):
            (destination / row["name"]).write_bytes(text)
        (destination / "manifest.json").write_bytes(manifest_bytes)
    return {"manifest_path": str(destination / "manifest.json"),
            "manifest_sha256": digest(manifest_bytes),
            "source_bytes": len(data), "source_sha256": expected_sha256,
            "chunk_count": len(chunks), "science_repeated": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.expected_sha256, args.destination)))
