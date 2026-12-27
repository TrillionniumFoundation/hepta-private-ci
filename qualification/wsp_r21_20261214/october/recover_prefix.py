"""Recover complete known-SHA stage0 members from an incomplete gzip/tar prefix.

The container is never declared complete or authentic as a whole. Independent
published member identities, not incomplete gzip checksums, authorize cache
insertion. This program does not decode quotes or access selection/final data.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tarfile
import tempfile
import zlib

MANIFEST_SHA = "1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae"
FIT_DAYS = (5, 6, 7, 8, 9, 12, 13, 14)
MAX_EXPANDED = 4 << 20


def sha(body):
    return hashlib.sha256(body).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_regular(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "not a regular file")
    body = path.read_bytes()
    after = path.lstat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(identity(before) == identity(after) and len(body) == after.st_size,
            "file changed during read")
    return body


def published_rows(path):
    body = read_regular(path)
    require(sha(body) == MANIFEST_SHA, "published manifest identity differs")
    manifest = json.loads(body)
    require(manifest["stage"] == 0 and [d["day"] for d in manifest["days"]] == list(FIT_DAYS),
            "not the exact eight fit dates")
    ordered = [h for d in manifest["days"] for h in d["hours"]]
    expected = [f"2026/09/{d:02}/{h:02}h_ticks.bi5" for d in FIT_DAYS for h in range(5, 16)]
    require([h["path"] for h in ordered] == expected, "not the exact 88-hour whitelist")
    return {h["path"]: h for h in ordered}


def complete_members(prefix, rows):
    """Validate complete tar members without assuming the gzip footer exists."""
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    expanded = decoder.decompress(prefix, MAX_EXPANDED + 1)
    require(len(expanded) <= MAX_EXPANDED and not decoder.unconsumed_tail,
            "expanded prefix exceeds its bound")
    require(not decoder.unused_data, "unexpected trailing gzip stream")
    accepted, details, seen = {}, [], set()
    cursor, stop, terminated = 0, None, False
    while cursor + 512 <= len(expanded):
        header = expanded[cursor:cursor + 512]
        if not any(header):
            require(not any(expanded[cursor:]), "nonzero data after tar terminator")
            terminated = True
            break
        info = tarfile.TarInfo.frombuf(header, "utf-8", "strict")
        require(info.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and not info.linkname,
                "nonregular or linked tar member")
        require(info.name not in seen, "duplicate member")
        seen.add(info.name)
        require(info.name in rows or info.name == "recovery.json", "member outside stage0 whitelist")
        require(type(info.size) is int and info.size >= 0, "invalid member length")
        if info.name in rows:
            require(info.size == rows[info.name]["bytes"], "member length differs from published hour")
        else:
            require(info.size <= 1 << 20, "excessive receipt length")
        start, end = cursor + 512, cursor + 512 + info.size
        if end > len(expanded):
            stop = {"kind": "truncated_member", "path": info.name,
                    "expected_bytes": info.size, "available_bytes": max(0, len(expanded) - start),
                    "accepted": False}
            break
        member = expanded[start:end]
        if info.name in rows:
            observed = sha(member)
            require(observed == rows[info.name]["sha256"], "complete member SHA differs from published hour")
            accepted[info.name] = member
            details.append({"path": info.name, "bytes": len(member), "sha256": observed,
                            "tar_header_offset": cursor, "tar_payload_offset": start,
                            "full_member_sha_verified": True})
        next_cursor = start + ((info.size + 511) // 512) * 512
        require(not any(expanded[end:min(next_cursor, len(expanded))]), "nonzero member padding")
        if next_cursor > len(expanded):
            stop = {"kind": "truncated_padding", "after_complete_member": info.name}
            break
        cursor = next_cursor
    if stop is None and not terminated:
        stop = {"kind": "incomplete_next_header", "available_bytes": len(expanded) - cursor}
    return accepted, {"gzip_eof_observed": decoder.eof, "tar_terminator_observed": terminated,
                      "expanded_prefix_bytes": len(expanded), "stop": stop,
                      "completed_members": details}


def publish_new(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(read_regular(path) == body, "existing file identity differs")
        return False
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink()
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return True


def recover(part, transfer_path, manifest_path, cache, receipt_path):
    transfer_bytes = read_regular(transfer_path)
    transfer = json.loads(transfer_bytes)
    require(Path(transfer["local_part"]).resolve() == part.resolve(), "partial path binding differs")
    prefix = read_regular(part)
    require(len(prefix) == transfer["next_offset"] < transfer["total_bytes"], "not the recorded partial prefix")
    offset = 0
    for chunk in transfer["saved_chunks"]:
        require(chunk["offset"] == offset and offset < chunk["next_offset"] <= len(prefix),
                "noncontiguous chunk record")
        require(sha(prefix[offset:chunk["next_offset"]]) == chunk["chunk_sha256"], "prefix chunk SHA differs")
        require(chunk["eof"] is False, "partial prefix contains an EOF chunk")
        offset = chunk["next_offset"]
    require(offset == len(prefix), "unverified prefix bytes")
    rows = published_rows(manifest_path)
    members, evidence = complete_members(prefix, rows)
    cache = cache.resolve(strict=True)
    existed = {}
    for name, body in members.items():
        path = cache / name
        require(path.parent.resolve().is_relative_to(cache), "destination escapes cache")
        existed[name] = path.exists()
        if existed[name]:
            require(read_regular(path) == body, "existing cache disagrees with published member")
    for name, body in members.items():
        publish_new(cache / name, body)
        require(sha(read_regular(cache / name)) == rows[name]["sha256"], "cache readback differs")
    ready = []
    for name, row in rows.items():
        path = cache / name
        if path.exists():
            body = read_regular(path)
            require(len(body) == row["bytes"] and sha(body) == row["sha256"], "existing stage0 identity differs")
            ready.append(name)
    result = {"schema": "hepta.wsp.r21.partial-container-complete-member.v1",
              "source_sha256": sha(Path(__file__).read_bytes()), "manifest_sha256": MANIFEST_SHA,
              "transfer_metadata_sha256": sha(transfer_bytes), "source_job_id": transfer["job_id"],
              "remote_version": transfer["remote_version"], "partial_archive_bytes": len(prefix),
              "partial_archive_sha256": sha(prefix), "expected_complete_archive_bytes": transfer["total_bytes"],
              "expected_complete_archive_sha256": transfer["helper_stdout_result"]["bundle_sha256"],
              "whole_container_complete": False, "whole_archive_sha256_verified": False,
              "acceptance_basis": "each complete regular BI5 member has exact published name, length and full SHA256",
              "evidence": evidence, "new_files": sum(not v for v in existed.values()),
              "existing_exact": sum(existed.values()), "local_ready_count": len(ready),
              "local_ready_paths": ready, "decoded_quotes": False, "selection_or_final_accessed": False}
    publish_new(receipt_path, (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("part", "transfer", "manifest", "cache", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    result = recover(args.part, args.transfer, args.manifest, args.cache, args.receipt)
    print(json.dumps({k: result[k] for k in ("new_files", "existing_exact", "local_ready_count",
                                           "whole_container_complete", "whole_archive_sha256_verified")}, sort_keys=True))


if __name__ == "__main__":
    main()
