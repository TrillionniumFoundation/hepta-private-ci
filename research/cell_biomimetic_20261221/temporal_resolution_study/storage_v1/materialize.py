"""Restore an exact-byte study snapshot into a new independent directory."""

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import tarfile
import tempfile

BASE = Path(__file__).resolve().parent
STUDY = BASE.parent
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def relative_name(name):
    parsed = PurePosixPath(name)
    if not name or not parsed.parts or parsed.is_absolute() or ".." in parsed.parts or "\\" in name or "\x00" in name or ":" in parsed.parts[0] or parsed.as_posix() != name:
        raise RuntimeError("Noncanonical relative path in manifest/archive")
    return parsed


def verified_bytes(path, expected):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Expected regular input file: " + str(path))
    data = path.read_bytes()
    if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
        raise RuntimeError("Stored input identity mismatch: " + str(path))
    return data


def materialize(destination):
    manifest_data = (BASE / "PACKAGE_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_data)
    files = manifest["original_files"]
    destination = Path(destination).resolve()
    if destination.exists() or destination == STUDY or STUDY in destination.parents:
        raise RuntimeError("Destination must be a new directory outside the original study")
    if not destination.parent.is_dir():
        raise RuntimeError("Destination parent must already exist")
    for name, info in files.items():
        relative_name(name)
        if not 0 <= info["bytes"] <= MAX_FILE_BYTES:
            raise RuntimeError("Restored-file size cap")
    if sum(info["bytes"] for info in files.values()) > MAX_TOTAL_BYTES:
        raise RuntimeError("Restored-total size cap")
    written = set()
    with tempfile.TemporaryDirectory(prefix="temporal-materialize-", dir=destination.parent) as temporary:
        staging = Path(temporary) / "study"
        staging.mkdir()

        def store(name, data):
            relative_name(name)
            expected = files[name]
            if name in written or len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
                raise RuntimeError("Duplicate or mismatched restored payload: " + name)
            target = staging / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            written.add(name)

        for name, info in files.items():
            if info["storage"] == "direct":
                path = STUDY / name
                if STUDY not in path.resolve().parents:
                    raise RuntimeError("Direct source escapes original study")
                store(name, verified_bytes(path, info))
        for package in manifest["packages"]:
            members = package["members"]
            if len(members) != len(set(members)) or any(files[name]["storage"] != package["id"] for name in members):
                raise RuntimeError("Package membership mismatch")
            pieces = []
            for part in package["parts"]:
                relative_name(part["path"])
                if part["bytes"] > manifest["part_cap_bytes"] or part["bytes"] > 500 * 1024:
                    raise RuntimeError("Stored part exceeds blob cap")
                path = BASE / part["path"]
                if BASE not in path.resolve().parents:
                    raise RuntimeError("Part path escapes package directory")
                pieces.append(verified_bytes(path, part))
            compressed = b"".join(pieces)
            if len(compressed) != package["compressed_bytes"] or sha(compressed) != package["compressed_sha256"]:
                raise RuntimeError("Concatenated archive identity mismatch")
            if package["encoding"] == "gzip":
                if len(members) != 1:
                    raise RuntimeError("Gzip package must contain one raw byte stream")
                size = files[members[0]]["bytes"]
                with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as source:
                    data = source.read(size + 1)
                    if source.read(1):
                        raise RuntimeError("Gzip payload exceeds declared size")
                store(members[0], data)
            elif package["encoding"] == "tar.xz":
                size = package["archive_bytes"]
                if not 0 <= size <= MAX_TOTAL_BYTES:
                    raise RuntimeError("Tar stream size cap")
                decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128 * 1024 * 1024)
                data = decoder.decompress(compressed, max_length=size + 1)
                if len(data) != size or not decoder.eof or decoder.unused_data:
                    raise RuntimeError("Unexpected XZ payload size or trailing stream")
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
                    entries = archive.getmembers()
                    if len(entries) != len(members) or {entry.name for entry in entries} != set(members):
                        raise RuntimeError("Unexpected tar member list")
                    for entry in entries:
                        relative_name(entry.name)
                        if not entry.isfile() or entry.linkname or entry.size != files[entry.name]["bytes"]:
                            raise RuntimeError("Only the declared regular tar payloads are allowed")
                        source = archive.extractfile(entry)
                        if source is None:
                            raise RuntimeError("Missing tar payload")
                        store(entry.name, source.read(entry.size + 1))
            else:
                raise RuntimeError("Unknown package encoding")
        if written != set(files):
            raise RuntimeError("Incomplete restored snapshot")
        receipt = {
            "status": "PASS", "materialized_utc": datetime.now(timezone.utc).isoformat(),
            "package_manifest_sha256": sha(manifest_data), "original_files_restored": len(written),
            "all_original_sha256_verified": True, "native_calls": 0, "readout_fits": 0,
            "output_directory": str(destination),
        }
        (staging / "MATERIALIZATION_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
        staging.rename(destination)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(materialize(args.destination)))
