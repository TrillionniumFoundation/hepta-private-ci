#!/usr/bin/env python3
"""Retain bounded failed-test evidence inside the existing Bazel log artifact."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import sys
import tempfile


MAX_REQUEST_BYTES = 1024 * 1024
MAX_TARGETS = 32
MAX_FILES = 64
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024


def identity(value):
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns


def windows_path(value):
    value = str(value).replace("/", "\\")
    if value.lower().startswith("\\\\?\\unc\\"):
        value = "\\\\" + value[8:]
    elif value.startswith("\\\\?\\"):
        value = value[4:]
    return PureWindowsPath(value)


def windows_handle_path(descriptor):
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    query = kernel.GetFinalPathNameByHandleW
    query.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    query.restype = wintypes.DWORD
    buffer = ctypes.create_unicode_buffer(32768)
    # FILE_NAME_NORMALIZED | VOLUME_NAME_DOS: inspect the opened object, not
    # its potentially replaced pathname. Any API failure refuses collection.
    size = query(msvcrt.get_osfhandle(descriptor), buffer, len(buffer), 0)
    if size == 0:
        raise ctypes.WinError(ctypes.get_last_error())
    if size >= len(buffer):
        raise OSError("opened file path exceeds Windows path buffer")
    return windows_path(buffer.value)


def verify_windows_handle(descriptor, root):
    opened = windows_handle_path(descriptor)
    if (
        not opened.is_absolute()
        or ".." in opened.parts
        or not opened.is_relative_to(windows_path(root))
    ):
        raise OSError("opened file is outside the canonical testlogs root")


def open_contained(source, root, flags):
    if os.name == "nt":
        return os.open(source, flags)
    if os.open not in os.supports_dir_fd:
        raise OSError("directory-relative file opening is unavailable")
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(root, directory_flags)
    try:
        parts = source.relative_to(root).parts
        for part in parts[:-1]:
            child = os.open(part, directory_flags, dir_fd=directory)
            os.close(directory)
            directory = child
        return os.open(parts[-1], flags | os.O_NOFOLLOW, dir_fd=directory)
    finally:
        os.close(directory)


def retain(source, root, destination, budget):
    record = {"requested_path": str(source)}
    try:
        source = source.resolve(strict=True)
        if not source.is_relative_to(root):
            return {**record, "status": "outside_testlogs"}
        before = source.stat()
        record.update(source=str(source), source_bytes=before.st_size)
        if not stat.S_ISREG(before.st_mode):
            return {**record, "status": "not_regular"}
        if budget["files"] >= MAX_FILES:
            return {**record, "status": "file_count_limit"}
        limit = min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - budget["bytes"])
        if limit <= 0:
            return {**record, "status": "total_byte_limit"}
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(open_contained(source, root, flags), "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or identity(opened) != identity(before):
                return {**record, "status": "source_changed"}
            if os.name == "nt":
                verify_windows_handle(stream.fileno(), root)
            offset = max(0, opened.st_size - limit)
            stream.seek(offset)
            data = stream.read(limit)
            after = os.fstat(stream.fileno())
            if os.name == "nt":
                verify_windows_handle(stream.fileno(), root)
        if identity(after) != identity(before) or identity(source.stat()) != identity(
            before
        ):
            return {**record, "status": "source_changed"}
        truncated = offset != 0 or len(data) != before.st_size
        if truncated:
            destination = destination.with_name(destination.name + ".tail")
        # Reserve the budget before writing: even a partial write must not let
        # later files exceed the hard disk budget.
        budget["files"] += 1
        budget["bytes"] += len(data)
        try:
            destination.write_bytes(data)
        except OSError as error:
            return {
                **record,
                "status": "write_failed",
                "unverified_output": destination.name,
                "error": str(error),
            }
        return {
            **record,
            "status": "retained",
            "saved_as": destination.name,
            "stored_bytes": len(data),
            "source_offset": offset,
            "truncated": truncated,
            "sha256_stored_bytes": hashlib.sha256(data).hexdigest(),
        }
    except FileNotFoundError:
        return {**record, "status": "missing"}
    except (OSError, RuntimeError, ValueError) as error:
        return {**record, "status": "unreadable", "error": str(error)}


def capture(raw, output_root):
    if len(raw) > MAX_REQUEST_BYTES:
        raise ValueError("failed-test request exceeds byte limit")
    fields = raw.split(b"\0")
    if fields[-1] != b"" or len(fields) % 2 != 0 or not all(fields[:-1]):
        raise ValueError("expected NUL-terminated testlogs root and target/path pairs")
    fields.pop()
    testlogs = Path(os.fsdecode(fields.pop(0)))
    requests = list(zip(fields[::2], fields[1::2]))
    output_root = output_root.resolve(strict=True)
    output = Path(tempfile.mkdtemp(prefix="failed-tests-", dir=output_root))
    manifest = {
        "schema_version": 1,
        "scope": "failed targets parsed by run-bazel-ci.sh; test.log and sibling test.xml only",
        "containment_method": (
            "windows_final_handle_path"
            if os.name == "nt"
            else "posix_directory_handles"
        ),
        "limits": {
            "request_bytes": MAX_REQUEST_BYTES,
            "targets": MAX_TARGETS,
            "files": MAX_FILES,
            "per_file_bytes": MAX_FILE_BYTES,
            "total_file_bytes": MAX_TOTAL_BYTES,
        },
        "requested_target_count": len(requests),
        "omitted_target_count": max(0, len(requests) - MAX_TARGETS),
        "requested_testlogs_root": str(testlogs),
        "targets": [],
    }
    budget = {"bytes": 0, "files": 0}
    try:
        root = testlogs.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Bazel testlogs root is not a directory")
        manifest["canonical_testlogs_root"] = str(root)
        for index, (target, path) in enumerate(requests[:MAX_TARGETS]):
            source = Path(os.fsdecode(path))
            entry = {"label": os.fsdecode(target), "files": []}
            for name in ("test.log", "test.xml"):
                record = retain(
                    source if name == "test.log" else source.with_name(name),
                    root,
                    output / f"{index:03d}-{name}",
                    budget,
                )
                entry["files"].append(record)
            manifest["targets"].append(entry)
    except (OSError, RuntimeError, ValueError) as error:
        manifest["root_error"] = str(error)
    manifest["file_slots_used"] = budget["files"]
    manifest["byte_budget_used"] = budget["bytes"]
    outputs = {path.name: path.stat().st_size for path in output.iterdir()}
    manifest["output_file_sizes"] = outputs
    manifest["stored_file_count"] = len(outputs)
    manifest["stored_file_bytes"] = sum(outputs.values())
    manifest["complete_requested_test_logs"] = (
        bool(requests)
        and "root_error" not in manifest
        and manifest["omitted_target_count"] == 0
        and all(
            record["status"] == "retained" and not record["truncated"]
            for entry in manifest["targets"]
            for record in entry["files"]
        )
    )
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        output = capture(raw, args.output_root)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Failed to retain Bazel test logs: {error}", file=sys.stderr)
        return 1
    print(f"Retained bounded Bazel test evidence: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
