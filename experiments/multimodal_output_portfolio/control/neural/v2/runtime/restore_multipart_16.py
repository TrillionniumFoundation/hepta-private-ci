#!/usr/bin/env python3
"""Reconstruct only declared multipart files after complete size/hash/CRC checks."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def digest_file(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            result.update(block)
    return result.hexdigest()


def safe_relative(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or "\\" in value or any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError("unsafe relative path")
    return path


def restore(input_root, manifest_path, output, expected_sha):
    raw = manifest_path.read_bytes()
    if len(raw) > 1048576 or hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("transport index identity mismatch")
    index = json.loads(raw)
    if index["schema"] != "hepta-multipart-artifacts-v1":
        raise ValueError("unsupported transport schema")
    if output == input_root or output.is_relative_to(input_root) or input_root.is_relative_to(output):
        raise ValueError("output overlaps transport input")
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be absent or empty")
    parts, archives, total = {}, {}, 0
    for row in index["artifacts"]:
        name = row["path"]
        if len(safe_relative(name).parts) != 1 or name in parts:
            raise ValueError("transport artifact names must be unique basenames")
        path = input_root / name
        if path.stat().st_size != row["bytes"] or digest_file(path) != row["sha256"]:
            raise ValueError("transport artifact identity mismatch: " + name)
        if not 0 <= row["bytes"] < 24 * 1024 * 1024:
            raise ValueError("transport artifact exceeds its bound")
        total += row["bytes"]
        parts[name] = row
        archives[name] = zipfile.ZipFile(path)
        names = archives[name].namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate ZIP members")
    if len(parts) != 16 or total > 512 * 1024 * 1024:
        raise ValueError("declared part count or aggregate bound mismatch")
    output.mkdir(parents=True, exist_ok=True)
    verified, used = [], set()
    try:
        for record in index["files"]:
            relative = safe_relative(record["path"])
            target = output.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            h, position = hashlib.sha256(), 0
            with target.open("xb") as stream:
                for chunk in record["chunks"]:
                    key = (chunk["artifact"], chunk["member"])
                    if key in used or key[0] not in archives or chunk["offset"] != position:
                        raise ValueError("duplicate, absent or discontinuous chunk")
                    used.add(key)
                    if not 0 <= chunk["bytes"] <= 1048576:
                        raise ValueError("chunk exceeds transport bound")
                    with archives[key[0]].open(key[1]) as incoming:
                        body = incoming.read(chunk["bytes"] + 1)
                    if len(body) != chunk["bytes"] or hashlib.sha256(body).hexdigest() != chunk["sha256"]:
                        raise ValueError("chunk length/hash mismatch")
                    stream.write(body)
                    h.update(body)
                    position += len(body)
            if position != record["bytes"] or h.hexdigest() != record["sha256"]:
                raise ValueError("reconstructed file identity mismatch")
            verified.append({"path": record["path"], "bytes": position, "sha256": h.hexdigest()})
        for name, archive in archives.items():
            if {(name, member) for member in archive.namelist()} != {pair for pair in used if pair[0] == name}:
                raise ValueError("unreferenced ZIP chunk")
        if len(verified) != index["file_count"] or sum(row["bytes"] for row in verified) != index["unpacked_bytes"]:
            raise ValueError("transport inventory mismatch")
        experiments = {}
        for manifest in sorted((output / "outputs").glob("*/artifact-manifest.json")):
            folder = manifest.parent
            value = json.loads(manifest.read_text())
            members = []
            for row in value["files"]:
                name = safe_relative(row["path"])
                path = folder.joinpath(*name.parts)
                if path.stat().st_size != row["bytes"] or digest_file(path) != row["sha256"]:
                    raise ValueError("experiment manifest member mismatch")
                members.append(row)
            result = json.loads((folder / "result.json").read_text())
            experiments[folder.name] = {
                "manifest_sha256": digest_file(manifest), "verified_members": len(members),
                "result_sha256": digest_file(folder / "result.json"),
                "result": {key: result.get(key) for key in ("complete", "outcome", "test_evaluated",
                    "old_sealed_data_opened", "source_sha256", "ridge_source_sha256",
                    "protocol_sha256", "device", "device_name", "cuda_available", "torch",
                    "elapsed_seconds", "failure")},
            }
        receipt = {"schema": "hepta-multipart-integrity-v1", "complete": True,
                   "request_id": index["request_id"], "index_sha256": expected_sha,
                   "artifacts": list(parts.values()), "verified_files": verified,
                   "verified_chunks": len(used), "unpacked_bytes": index["unpacked_bytes"],
                   "experiments": experiments}
        (output / "transport_manifest.json").write_bytes(raw)
        (output / "transport_integrity.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        return receipt
    finally:
        for archive in archives.values():
            archive.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("input", "manifest", "output", "sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    report = restore(Path(args.input).resolve(), Path(args.manifest).resolve(),
                     Path(args.output).resolve(), args.sha256)
    print(json.dumps({"complete": report["complete"], "verified_files": len(report["verified_files"]),
                      "verified_chunks": report["verified_chunks"], "unpacked_bytes": report["unpacked_bytes"],
                      "experiments": report["experiments"]}))
