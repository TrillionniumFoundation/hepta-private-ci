"""Losslessly bundle original results with byte deduplication and bounded parts."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

LIMIT = 16 * 1024 * 1024
TOTAL_LIMIT = 512 * 1024 * 1024
PART_SIZE = 512 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(source, destination):
    destination.mkdir(parents=True, exist_ok=False)
    records, blobs, total = [], {}, 0
    for scope in ("frozen", "results"):
        for path in sorted((source / scope).rglob("*")):
            if path.is_dir():
                continue
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
                raise ValueError("unique bounded regular evidence file required")
            raw = path.read_bytes()
            total += len(raw)
            if total > TOTAL_LIMIT:
                raise ValueError("evidence budget exceeded")
            pin = sha(raw)
            blobs.setdefault(pin, raw)
            records.append({"path": path.relative_to(source).as_posix(), "sha256": pin,
                            "bytes": len(raw), "mode": stat.S_IMODE(info.st_mode)})
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for pin, raw in sorted(blobs.items()):
            info = zipfile.ZipInfo(pin)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw)
    payload, parts = memory.getvalue(), []
    for start in range(0, len(payload), PART_SIZE):
        raw = payload[start:start+PART_SIZE]
        name = f"payload.part-{len(parts):03d}"
        (destination / name).write_bytes(raw)
        parts.append({"path": name, "sha256": sha(raw), "bytes": len(raw)})
    manifest = {"profile": "hepta.trajectory.lossless-bundle.v1", "records": records,
                "payload_parts": parts, "payload_sha256": sha(payload), "payload_bytes": len(payload),
                "original_file_bytes": total, "unique_blobs": len(blobs),
                "original_local_files_retained": True}
    (destination / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\n")
    verify(destination, source=source)
    print(json.dumps({"files": len(records), "original_bytes": total,
                      "packed_bytes": len(payload), "unique_blobs": len(blobs), "parts": len(parts)}))


def verify(bundle, source=None, destination=None):
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    if manifest["profile"] != "hepta.trajectory.lossless-bundle.v1" or len(manifest["records"]) > 4096:
        raise ValueError("unknown or excessive manifest")
    parts = manifest["payload_parts"]
    if not 1 <= len(parts) <= 1024:
        raise ValueError("bounded payload parts required")
    blocks = []
    for i, part in enumerate(parts):
        if part["path"] != f"payload.part-{i:03d}":
            raise ValueError("unexpected part path")
        raw = (bundle / part["path"]).read_bytes()
        if len(raw) > PART_SIZE or len(raw) != part["bytes"] or sha(raw) != part["sha256"]:
            raise ValueError("payload part differs")
        blocks.append(raw)
    payload = b"".join(blocks)
    if len(payload) != manifest["payload_bytes"] or sha(payload) != manifest["payload_sha256"]:
        raise ValueError("payload differs")
    if destination:
        destination.mkdir(parents=True, exist_ok=False)
    seen, total = set(), 0
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        expected = {r["sha256"] for r in manifest["records"]}
        if set(z.namelist()) != expected or len(z.namelist()) != len(expected):
            raise ValueError("blob inventory differs")
        for r in manifest["records"]:
            name, pin = PurePosixPath(r["path"]), r["sha256"]
            if (name.is_absolute() or ".." in name.parts or name.parts[0] not in ("frozen", "results")
                    or name in seen or len(pin) != 64 or any(c not in "0123456789abcdef" for c in pin)
                    or r["mode"] not in (0o600, 0o644, 0o700, 0o755)):
                raise ValueError("invalid evidence path, digest or mode")
            seen.add(name)
            if z.getinfo(pin).file_size > LIMIT:
                raise ValueError("blob exceeds bound")
            with z.open(pin) as stream:
                raw = stream.read(LIMIT+1)
            total += len(raw)
            if len(raw) != r["bytes"] or len(raw) > LIMIT or total > TOTAL_LIMIT or sha(raw) != pin:
                raise ValueError("evidence bytes differ")
            if source and ((source / name).read_bytes() != raw or stat.S_IMODE((source / name).stat().st_mode) != r["mode"]):
                raise ValueError("bundle differs from original file")
            if destination:
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(raw)
                os.chmod(path, r["mode"])
    return {"verified_files": len(seen), "verified_bytes": total}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("pack", "verify", "unpack"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path, nargs="?")
    args = parser.parse_args()
    if args.command == "pack":
        pack(args.source.resolve(), args.destination.resolve())
    else:
        print(json.dumps(verify(args.source.resolve(), destination=args.destination.resolve() if args.destination else None)))
