#!/usr/bin/env python3
"""Reassemble raw-byte-parts-v1 without overwriting any existing target.

Standard library only. No deserialization of NPZ data and no model execution.
A SHA check verifies bytes against the supplied manifest; it is not a signature.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

SCHEMA = "raw-byte-parts-v1"
CHUNK_BYTES = 1024 * 1024


def fail(message):
    raise ValueError(message)


def integer(value, label):
    if type(value) is not int or value < 0:
        fail(label + " must be a nonnegative integer")
    return value


def digest(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        fail(label + " must be 64 lowercase hexadecimal characters")
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate JSON key: " + key)
        result[key] = value
    return result


def read_manifest(path):
    with path.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle, object_pairs_hook=unique_object)
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        fail("unsupported manifest schema")
    output = manifest.get("output")
    if not isinstance(output, dict):
        fail("output must be an object")
    name = output.get("name")
    if (not isinstance(name, str) or not name or name in (".", "..")
            or Path(name).name != name or "/" in name or "\\" in name):
        fail("output.name must be a single filename")
    total = integer(output.get("bytes"), "output.bytes")
    expected = digest(output.get("sha256"), "output.sha256")
    parts = manifest.get("parts")
    if not isinstance(parts, list) or (total and not parts):
        fail("parts must be a list covering the output")
    base = path.parent.resolve(strict=True)
    checked = []
    used_paths = set()
    for index, part in enumerate(parts):
        if not isinstance(part, dict):
            fail("each part must be an object")
        relative = part.get("path")
        if not isinstance(relative, str) or not relative:
            fail("part.path must be a relative file path")
        child = Path(relative)
        if child.is_absolute() or ".." in child.parts:
            fail("part path must stay within the manifest directory")
        resolved = (base / child).resolve(strict=True)
        try:
            resolved.relative_to(base)
        except ValueError:
            fail("resolved part path leaves the manifest directory")
        if not resolved.is_file():
            fail("part is not a regular file: " + relative)
        if resolved in used_paths:
            fail("duplicate part path")
        used_paths.add(resolved)
        offset = integer(part.get("offset"), "part.offset")
        size = integer(part.get("bytes"), "part.bytes")
        if size == 0:
            fail("empty parts are not permitted")
        sha = digest(part.get("sha256"), "part.sha256")
        checked.append((offset, size, sha, relative, resolved))
    checked.sort(key=lambda part: part[0])
    next_offset = 0
    for offset, size, sha, relative, resolved in checked:
        if offset != next_offset:
            fail("parts contain a gap, overlap, or duplicate offset")
        next_offset += size
    if next_offset != total:
        fail("part byte count does not equal output.bytes")
    return name, total, expected, checked


def rebuild(manifest_path, output_path=None):
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    manifest_path = Path(manifest_path).absolute()
    name, total, expected, parts = read_manifest(manifest_path)
    target = Path(output_path).absolute() if output_path else manifest_path.parent / name
    if os.path.lexists(target):
        raise FileExistsError("refusing to overwrite existing target: " + str(target))
    if not target.parent.is_dir():
        raise FileNotFoundError("output parent directory must already exist")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix="." + target.name + ".partial-", dir=str(target.parent)
    )
    temporary = Path(temporary_name)
    whole = hashlib.sha256()
    written = 0
    part_results = []
    try:
        with os.fdopen(descriptor, "wb") as destination:
            for offset, size, sha, relative, source in parts:
                if written != offset:
                    fail("internal write offset does not match manifest")
                part_hash = hashlib.sha256()
                count = 0
                with source.open("rb") as handle:
                    while True:
                        block = handle.read(CHUNK_BYTES)
                        if not block:
                            break
                        count += len(block)
                        if count > size:
                            fail("part exceeds declared bytes: " + relative)
                        part_hash.update(block)
                        whole.update(block)
                        destination.write(block)
                if count != size or part_hash.hexdigest() != sha:
                    fail("part bytes/SHA256 mismatch: " + relative)
                written += count
                part_results.append({"path": relative, "offset": offset,
                                     "bytes": count, "sha256": sha})
            if written != total or whole.hexdigest() != expected:
                fail("whole-file bytes/SHA256 mismatch")
            destination.flush()
            os.fsync(destination.fileno())
        # Same-directory hard link publishes atomically and fails if target exists.
        # Unlike replace/rename, this cannot overwrite a concurrent creator.
        os.link(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"schema": SCHEMA, "output": str(target), "bytes": written,
            "sha256": whole.hexdigest(), "parts_verified": part_results,
            "publication": "atomic hard link; existing target refused",
            "wall_seconds": time.perf_counter() - wall_start,
            "cpu_seconds": time.process_time() - cpu_start}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="raw-byte-parts-v1 JSON manifest")
    parser.add_argument("--out", help="new output path; never overwritten")
    args = parser.parse_args()
    result = rebuild(args.manifest, args.out)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
