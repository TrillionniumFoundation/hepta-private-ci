"""Recover pinned result bytes only; never import the experiment or run a model."""

import hashlib
import io
import json
import lzma
from pathlib import Path, PurePosixPath
import resource
import time
import zipfile


ROOT = Path(__file__).resolve().parent
CAP = 80 << 20


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    transfer = json.loads((ROOT / "ARCHIVE_TRANSFER.json").read_bytes())
    collection = json.loads((ROOT / "COLLECTION.json").read_bytes())
    require(collection["complete"] is True and len(collection["files"]) == 82, "complete collection")
    require(transfer["size"] == collection["archive"]["bytes"] == 3159644
            and transfer["sha256"] == collection["archive"]["sha256"], "fixed archive identity")
    parts = []
    for offset in range(0, transfer["size"], 65536):
        stem = ROOT / "archive_chunks" / f"{offset:08d}"
        raw, meta = stem.with_suffix(".part").read_bytes(), json.loads(stem.with_suffix(".json").read_bytes())
        length = min(65536, transfer["size"] - offset)
        require(meta["version"] == transfer["version"] and meta["offset"] == offset
                and meta["next_offset"] == offset + length and meta["bytes"] == len(raw) == length
                and meta["chunk_sha256"] == sha(raw)
                and meta["eof"] == (offset + length == transfer["size"]), "complete pinned chunk")
        parts.append(raw)
    packed = b"".join(parts)
    require(len(packed) == transfer["size"] and sha(packed) == transfer["sha256"], "complete XZ hash")
    with (ROOT / "RESULTS.zip.xz").open("xb") as stream:
        stream.write(packed)
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=512 << 20)
    zipped = decoder.decompress(packed, max_length=CAP + 1)
    require(decoder.eof and not decoder.unused_data and len(zipped) <= CAP, "one bounded XZ stream")
    require(len(zipped) == collection["uncompressed_zip"]["bytes"]
            and sha(zipped) == collection["uncompressed_zip"]["sha256"], "original ZIP identity")
    target = ROOT / "originals"
    target.mkdir(exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(zipped)) as archive:
        entries = archive.infolist()
        require(len(entries) == len({row.filename for row in entries}) == 82, "unique archive members")
        require({row.filename for row in entries} == set(collection["files"]), "exact complete member set")
        for row in entries:
            name, pin = row.filename, collection["files"][row.filename]
            path = PurePosixPath(name)
            require(not path.is_absolute() and all(x not in ("", ".", "..") for x in name.split("/"))
                    and not row.is_dir() and row.compress_type == zipfile.ZIP_STORED
                    and row.file_size == pin["bytes"] <= 4 << 20, "bounded ordinary member")
            raw = archive.read(row)
            require(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "member original bytes")
            output = target / name
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as stream:
                stream.write(raw)
    report = {"schema": "hepta.actor-budget-boundary.original-recovery.v1", "complete": True,
              "archive_bytes": len(packed), "archive_sha256": sha(packed), "members": 82,
              "member_bytes": sum(row["bytes"] for row in collection["files"].values()),
              "zip_bytes": len(zipped), "zip_sha256": sha(zipped), "chunk_count": len(parts),
              "all_original_members_extracted": True, "scientific_code_executed": False,
              "model_forwards": 0, "wall_seconds": time.monotonic() - started,
              "verifier_sha256": sha(Path(__file__).read_bytes())}
    with (ROOT / "RECOVERY_RESULT.json").open("x") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
