"""Reconstruct five isolated Rust candidates from exact original bytes.

This does not modify a checkout, run Git, import candidates or build Rust.
"""
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

MAX_SOURCE = 65536

def need(condition, message):
    if not condition:
        raise ValueError(message)

def read_bytes(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_link")
        need(before.st_size <= maximum, "read_cap")
        chunks, total = [], 0
        while True:
            amount = min(16384, maximum + 1 - total)
            need(amount > 0, "read_cap")
            chunk = os.read(fd, amount)
            total += len(chunk)
            need(total <= maximum, "read_cap")
            if not chunk:
                break
            chunks.append(chunk)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "read_identity_changed")
        return b"".join(chunks)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as close_error:
            if primary is None:
                raise
            primary.add_note("secondary close failure: " + type(close_error).__name__)

def pin(raw, size, expected):
    need(len(raw) == size and hashlib.sha256(raw).hexdigest() == expected, "byte_pin")

def main():
    need(len(sys.argv) == 4, "args: main_checkout research_checkout new_owned_output")
    main_root, research_root, output = map(Path, sys.argv[1:])
    manifest = Path(__file__).resolve().parent.parent / "PATCH_MAP.json"
    raw_map = read_bytes(manifest, MAX_SOURCE)
    pin(raw_map, 6441, "9ed1cd26408f4b8fe3823e456213ffcef33df8bdd9782d3b963befba235f86b0")
    mapping = json.loads(raw_map)
    need(mapping["schema"] == "hepta.complete-policy-column.source-patch-map.v1", "mapping_schema")
    prepared, originals = [], []
    for row in mapping["rows"]:
        relative = Path(row["path"])
        need(not relative.is_absolute() and ".." not in relative.parts, "safe_relative")
        need(row["role"] in ("main", "research"), "baseline_role")
        root = main_root if row["role"] == "main" else research_root
        source_path = root / relative
        original = read_bytes(source_path, MAX_SOURCE)
        pin(original, row["original_bytes"], row["original_sha256"])
        text = original.decode("utf-8")
        for change in row["changes"]:
            if change["kind"] == "append":
                text += change["text"]
            else:
                need(change["kind"] == "replace_once" and text.count(change["old"]) == 1,
                     "strict_single_anchor")
                text = text.replace(change["old"], change["new"], 1)
        candidate = text.encode("utf-8")
        pin(candidate, row["candidate_bytes"], row["candidate_sha256"])
        prepared.append((output / row["role"] / relative, candidate))
        originals.append((source_path, original))
    need(len(prepared) == 5, "five_files_only")
    output.mkdir(mode=0o700)
    written = []
    for target, candidate in prepared:
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        primary = None
        try:
            offset = 0
            while offset < len(candidate):
                n = os.write(fd, candidate[offset:])
                need(n > 0, "short_write")
                offset += n
            os.fsync(fd)
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                os.close(fd)
            except BaseException as close_error:
                if primary is None:
                    raise
                primary.add_note("secondary close failure: " + type(close_error).__name__)
        need(read_bytes(target, MAX_SOURCE) == candidate, "candidate_readback")
        written.append({"path": str(target), "bytes": len(candidate),
                        "sha256": hashlib.sha256(candidate).hexdigest()})
    for source_path, original in originals:
        need(read_bytes(source_path, MAX_SOURCE) == original, "source_final_identity")
    need(read_bytes(manifest, MAX_SOURCE) == raw_map, "mapping_final_identity")
    print(json.dumps({"schema": "hepta.policy-column.byte-materialization.v1",
                      "files": written, "candidate_execution": False}, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
