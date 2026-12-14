#!/usr/bin/env python3
"""Recover complete local ZIP members, never invent a complete archive."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import zlib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def recover(archive, output, expected_sha):
    payload = archive.read_bytes()
    if sha(payload) != expected_sha:
        raise ValueError("provider archive SHA mismatch")
    output.mkdir(parents=True, exist_ok=True)
    cursor, rows, stop = 0, [], None
    while cursor < len(payload):
        if cursor + 30 > len(payload):
            stop = {"offset": cursor, "reason": "incomplete_local_header"}
            break
        fields = struct.unpack_from("<IHHHHHIIIHH", payload, cursor)
        signature, version, flags, method, mtime, mdate, crc, compressed, size, name_len, extra_len = fields
        if signature in (0x02014B50, 0x06054B50):
            stop = {"offset": cursor, "reason": "central_directory_encountered"}
            break
        if signature != 0x04034B50 or flags & 1 or flags & 8:
            stop = {"offset": cursor, "reason": "unsupported_or_invalid_header", "signature": signature, "flags": flags}
            break
        header_end = cursor + 30 + name_len + extra_len
        if header_end > len(payload):
            stop = {"offset": cursor, "reason": "incomplete_header_fields"}
            break
        name = payload[cursor + 30:cursor + 30 + name_len].decode("utf-8" if flags & 0x800 else "cp437")
        pure = PurePosixPath(name)
        if pure.is_absolute() or any(part in ("", ".", "..") for part in name.split("/")) or "\\" in name:
            raise ValueError("unsafe member path")
        if size == 0xFFFFFFFF or compressed == 0xFFFFFFFF:
            extra = payload[cursor + 30 + name_len:header_end]
            offset = 0
            found = False
            while offset + 4 <= len(extra):
                tag, length = struct.unpack_from("<HH", extra, offset)
                field = extra[offset + 4:offset + 4 + length]
                if tag == 1:
                    pos = 0
                    if size == 0xFFFFFFFF:
                        size = struct.unpack_from("<Q", field, pos)[0]
                        pos += 8
                    if compressed == 0xFFFFFFFF:
                        compressed = struct.unpack_from("<Q", field, pos)[0]
                    found = True
                    break
                offset += 4 + length
            if not found:
                raise ValueError("ZIP64 sizes absent")
        if size > 134217728:
            raise ValueError("member exceeds recovery bound")
        end = header_end + compressed
        if end > len(payload):
            stop = {"offset": cursor, "reason": "incomplete_member", "path": name,
                    "declared_compressed_bytes": compressed, "available_compressed_bytes": len(payload) - header_end}
            break
        encoded = payload[header_end:end]
        try:
            if method == 0:
                decoded = encoded
            elif method == 8:
                decoder = zlib.decompressobj(-15)
                decoded = decoder.decompress(encoded, size + 1)
                if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                    raise ValueError("incomplete deflate stream")
            else:
                raise ValueError("unsupported compression")
            if len(decoded) != size or zlib.crc32(decoded) & 0xFFFFFFFF != crc:
                raise ValueError("member length or CRC mismatch")
        except (ValueError, zlib.error) as error:
            stop = {"offset": cursor, "reason": str(error), "path": name}
            break
        target = output.joinpath(*pure.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_bytes() != decoded:
                raise ValueError("existing recovered member mismatch")
        else:
            target.write_bytes(decoded)
        rows.append({"path": name, "bytes": size, "sha256": sha(decoded), "crc32": f"{crc:08x}",
                     "header_offset": cursor, "end_offset": end})
        cursor = end
    manifest_checks = {}
    for stage in ("control_v2", "intervention"):
        base = output / "outputs" / stage
        manifest = base / "artifact-manifest.json"
        if not manifest.is_file():
            manifest_checks[stage] = {"manifest_available": False}
            continue
        value = json.loads(manifest.read_text())
        complete, missing = [], []
        for item in value["files"]:
            relative = PurePosixPath(item["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("unsafe manifest member")
            candidate = base.joinpath(*relative.parts)
            if not candidate.is_file():
                missing.append(item)
            else:
                body = candidate.read_bytes()
                if len(body) != item["bytes"] or sha(body) != item["sha256"]:
                    raise ValueError("recovered experiment manifest mismatch")
                complete.append(item)
        manifest_checks[stage] = {"manifest_available": True, "manifest_bytes": manifest.stat().st_size,
                                 "manifest_sha256": sha(manifest.read_bytes()), "complete_members": complete,
                                 "missing_members": missing, "all_manifest_members_verified": not missing}
    result = {"schema": "hepta-truncated-zip-recovery-v1", "provider_archive_bytes": len(payload),
              "provider_archive_sha256": expected_sha, "archive_complete_claim": False,
              "complete_members": rows, "stopped": stop, "consumed_prefix_bytes": cursor,
              "experiment_manifests": manifest_checks}
    save(output / "recovery_receipt.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    report = recover(Path(args.archive), Path(args.output), args.sha256)
    print(json.dumps({"archive_bytes": report["provider_archive_bytes"],
                      "archive_sha256": report["provider_archive_sha256"],
                      "complete_members": len(report["complete_members"]), "stopped": report["stopped"],
                      "stages": {name: {"manifest_available": value["manifest_available"],
                          "complete_members": len(value.get("complete_members", [])),
                          "missing_members": len(value.get("missing_members", [])),
                          "all_manifest_members_verified": value.get("all_manifest_members_verified")}
                          for name, value in report["experiment_manifests"].items()}}))
