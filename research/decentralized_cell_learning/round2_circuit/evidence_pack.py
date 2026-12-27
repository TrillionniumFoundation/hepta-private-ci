"""Losslessly pack repeated native bytes; keep original local archives intact."""
import base64
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

LIMIT = 16_777_216
STAGES = ("execution_attempt_01", "buffered_followup_attempt_01", "shared_router_followup_attempt_01",
          "reusable_group_followup_attempt_01")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_raw(path, compressed):
    if compressed:
        with gzip.open(path, "rb") as stream:
            raw = stream.read(LIMIT + 1)
    else:
        raw = path.read_bytes()
    if len(raw) > LIMIT:
        raise ValueError("raw record exceeds the declared bound")
    return raw


def pack(root, output):
    output.mkdir(parents=True, exist_ok=False)
    (output / "blobs").mkdir()
    records, bodies = [], set()
    original_bytes = 0
    for stage in STAGES:
        paths = sorted(path for path in (root / stage).iterdir()
                       if path.name.endswith((".stdout.json.gz", ".journal.jsonl.gz", ".stderr.txt")))
        for path in paths:
            compressed = path.name.endswith(".gz")
            raw = read_raw(path, compressed)
            prefix, body, suffix = b"", raw, b""
            if path.name.endswith(".stdout.json.gz") and b'"rows":' in raw:
                text = raw.decode("utf-8")
                start = text.index('"rows":') + len('"rows":')
                _, end = json.JSONDecoder().raw_decode(text, start)
                prefix, body, suffix = (part.encode("utf-8") for part in (text[:start], text[start:end], text[end:]))
                assert prefix + body + suffix == raw
            digest = sha(body)
            if digest not in bodies:
                (output / "blobs" / f"{digest}.raw.gz").write_bytes(gzip.compress(body, mtime=0))
                bodies.add(digest)
            original_bytes += path.stat().st_size
            records.append({"path": str(path.relative_to(root)), "compressed_container": compressed,
                "source_container_sha256": sha(path.read_bytes()), "raw_sha256": sha(raw), "raw_bytes": len(raw),
                "prefix_base64": base64.b64encode(prefix).decode(), "body_sha256": digest,
                "suffix_base64": base64.b64encode(suffix).decode()})
    value = {"profile": "hepta.native-evidence.lossless-content-pack.v1", "records": records,
        "distinct_body_blobs": len(bodies), "original_container_bytes": original_bytes,
        "scope": "Exact uncompressed native stdout, journals and stderr. Gzip containers can differ across zlib versions.",
        "all_original_local_files_retained": True}
    (output / "manifest.json").write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")
    verify(output, root)
    print(json.dumps({"status": "packed_and_source_verified", "records": len(records), "bodies": len(bodies),
        "original_container_bytes": original_bytes, "packed_bytes": sum(p.stat().st_size for p in output.rglob("*") if p.is_file())}))


def reconstructed(pack_dir, record):
    name = PurePosixPath(record["path"])
    if name.is_absolute() or ".." in name.parts or name.parts[0] not in STAGES:
        raise ValueError("invalid evidence record path")
    digest = record["body_sha256"]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("invalid content digest")
    body = read_raw(pack_dir / "blobs" / f"{digest}.raw.gz", True)
    if sha(body) != digest:
        raise ValueError("body digest mismatch")
    raw = base64.b64decode(record["prefix_base64"], validate=True) + body + base64.b64decode(record["suffix_base64"], validate=True)
    if len(raw) != record["raw_bytes"] or len(raw) > LIMIT or sha(raw) != record["raw_sha256"]:
        raise ValueError("reconstructed native bytes differ")
    return name, raw


def verify(pack_dir, source=None, destination=None):
    manifest = json.loads((pack_dir / "manifest.json").read_text())
    if manifest["profile"] != "hepta.native-evidence.lossless-content-pack.v1" or len(manifest["records"]) > 1000:
        raise ValueError("unknown pack or record limit")
    if destination:
        destination.mkdir(parents=True, exist_ok=False)
    seen = set()
    for record in manifest["records"]:
        name, raw = reconstructed(pack_dir, record)
        if name in seen:
            raise ValueError("duplicate destination")
        seen.add(name)
        if source:
            path = source / name
            if sha(path.read_bytes()) != record["source_container_sha256"] or read_raw(path, record["compressed_container"]) != raw:
                raise ValueError("pack differs from retained source")
        if destination:
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0) if record["compressed_container"] else raw)
    return len(seen)


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "pack":
        pack(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    elif action == "verify":
        print(json.dumps({"verified_records": verify(Path(sys.argv[2]).resolve())}))
    elif action == "unpack":
        print(json.dumps({"restored_records": verify(Path(sys.argv[2]).resolve(), destination=Path(sys.argv[3]).resolve())}))
    else:
        raise SystemExit("usage: evidence_pack.py pack SOURCE_ROOT NEW_PACK | verify PACK | unpack PACK NEW_DESTINATION")
