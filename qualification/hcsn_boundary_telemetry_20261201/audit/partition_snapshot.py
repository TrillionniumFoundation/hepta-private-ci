"""Partition the fixed audit records without changing their content or order.

Each part is an independently readable JSON array or TSV file. The index pins
both the original artifact and its uncompressed bytes. No size-policy allowance
is added. Reassembly verifies the original compressed SHA as well as every part.
"""

import argparse
import gzip
import hashlib
import json
from pathlib import Path


SPECS = (
    ("current_main_manifest.json.gz", "main_paths", 3000, "json"),
    ("current_refs.tsv.gz", "remote_refs", 6000, "tsv"),
)
LIMIT = 500 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(records, kind):
    if kind == "json":
        return json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode()
    return b"".join(records)


def decode(raw, kind):
    return json.loads(raw) if kind == "json" else raw.splitlines(keepends=True)


def partition(source, output):
    output.mkdir(parents=True, exist_ok=True)
    index = {
        "schema": "hepta.audit-record-parts.v1",
        "original_commit": "19a60900206032573dfff8491c5e4539bbdab154",
        "size_limit_bytes": LIMIT,
        "artifacts": [],
    }
    for name, stem, count, kind in SPECS:
        original = (source / name).read_bytes()
        raw = gzip.decompress(original)
        records = decode(raw, kind)
        if encode(records, kind) != raw:
            raise ValueError("source format does not round-trip byte for byte")
        artifact = {
            "original_name": name,
            "original_gzip_sha256": sha(original),
            "original_gzip_bytes": len(original),
            "raw_sha256": sha(raw),
            "raw_bytes": len(raw),
            "records": len(records),
            "format": kind,
            "parts": [],
        }
        for number, start in enumerate(range(0, len(records), count)):
            subset = records[start:start + count]
            part_raw = encode(subset, kind)
            packed = gzip.compress(part_raw, mtime=0)
            if len(packed) > LIMIT:
                raise ValueError("part exceeds unchanged repository size limit")
            part_name = f"{stem}_{number:03d}.{kind}.gz"
            (output / part_name).write_bytes(packed)
            artifact["parts"].append({
                "path": part_name,
                "first_record": start,
                "records": len(subset),
                "bytes": len(packed),
                "sha256": sha(packed),
                "raw_sha256": sha(part_raw),
            })
        index["artifacts"].append(artifact)
    (output / "snapshot_index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n"
    )
    return verify(output)


def verify(output):
    index = json.loads((output / "snapshot_index.json").read_text())
    results = []
    for artifact in index["artifacts"]:
        records = []
        for part in artifact["parts"]:
            packed = (output / part["path"]).read_bytes()
            if len(packed) != part["bytes"] or sha(packed) != part["sha256"]:
                raise ValueError("part bytes differ: " + part["path"])
            raw = gzip.decompress(packed)
            subset = decode(raw, artifact["format"])
            if (sha(raw) != part["raw_sha256"] or
                    part["first_record"] != len(records) or
                    len(subset) != part["records"]):
                raise ValueError("part content or order differs: " + part["path"])
            records.extend(subset)
        raw = encode(records, artifact["format"])
        if len(records) != artifact["records"] or sha(raw) != artifact["raw_sha256"]:
            raise ValueError("reassembled artifact differs")
        recompressed = gzip.compress(raw, mtime=0)
        if sha(recompressed) != artifact["original_gzip_sha256"]:
            raise ValueError("original gzip differs (check zlib/runtime version)")
        results.append({"original_name": artifact["original_name"],
                        "records": len(records), "parts": len(artifact["parts"]),
                        "raw_and_original_gzip_verified": True})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    result = partition(args.source, args.output) if args.source else verify(args.output)
    print(json.dumps(result, indent=2))
