#!/usr/bin/env python3
"""Retain bounded native qualification diagnostics, including child failures."""

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

FILE_LIMIT = 16 * 1024**2
TOTAL_LIMIT = 64 * 1024**2
ENTRY_LIMIT = 4096
MANIFEST_LIMIT = 4 * 1024**2
RESERVE_BYTES = 96 * 1024**2


def atomic_write(path, raw):
    """Publish only complete bytes; retain no partial destination on ENOSPC."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=".diagnostic-", dir=path.parent)
    temporary = Path(name)
    try:
        remaining = memoryview(raw)
        while remaining:
            count = os.write(descriptor, remaining)
            if count == 0:
                raise OSError("diagnostic write made no progress")
            remaining = remaining[count:]
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = None
        temporary.replace(path)
    finally:
        if descriptor is not None:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)


def run_identity(env):
    mode, run, attempt = (
        env[key] for key in ("HIA_CONSUMER_MODE", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    )
    if mode not in ("default", "native") or not all(
        re.fullmatch(r"[0-9]+", x) for x in (run, attempt)
    ):
        raise ValueError("expected the explicit native/default workflow run identity")
    temporary = Path(env["RUNNER_TEMP"])
    if not temporary.is_absolute() or temporary.is_symlink():
        raise ValueError("RUNNER_TEMP must be an absolute real directory")
    temporary = temporary.resolve(strict=True)
    if not temporary.is_dir() or temporary == Path("/"):
        raise ValueError("RUNNER_TEMP must be an existing non-root directory")
    return temporary, mode, run, attempt, "-".join((mode, run, attempt))


def reserve_space(env):
    temporary, _, _, _, suffix = run_identity(env)
    directory = temporary / ("hia-diagnostics-reserve-" + suffix)
    directory.mkdir(mode=0o700)
    path = directory / "payload"
    with path.open("xb") as stream:
        os.posix_fallocate(stream.fileno(), 0, RESERVE_BYTES)
        os.fsync(stream.fileno())
        info = os.fstat(stream.fileno())
    if info.st_blocks * 512 < RESERVE_BYTES or info.st_nlink != 1:
        raise ValueError("diagnostic reserve must occupy real exclusive disk blocks")
    record = {
        "schema": "hia.native.diagnostic-reserve.v1",
        "device": info.st_dev,
        "inode": info.st_ino,
        "bytes": info.st_size,
        "allocated_bytes": info.st_blocks * 512,
    }
    atomic_write(
        directory / "identity.json",
        (json.dumps(record, sort_keys=True) + "\n").encode(),
    )
    return record


def release_reserve(temporary, suffix):
    directory = temporary / ("hia-diagnostics-reserve-" + suffix)
    if not directory.exists():
        return {"status": "absent"}
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("diagnostic reserve directory changed")
    identity = directory / "identity.json"
    with os.fdopen(
        os.open(identity, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > 4096:
            raise ValueError("diagnostic reserve identity is invalid")
        raw = stream.read(4097)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if len(raw) != before.st_size or any(
        getattr(before, key) != getattr(after, key) for key in fields
    ):
        raise ValueError("diagnostic reserve identity changed during read")
    record = json.loads(raw)
    if not isinstance(record, dict):
        raise ValueError("diagnostic reserve identity must be an object")
    path = directory / "payload"
    with os.fdopen(
        os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK), "r+b"
    ) as stream:
        info = os.fstat(stream.fileno())
        if (
            record.get("schema") != "hia.native.diagnostic-reserve.v1"
            or not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or (info.st_dev, info.st_ino, info.st_size)
            != (record.get("device"), record.get("inode"), RESERVE_BYTES)
            or record.get("bytes") != RESERVE_BYTES
        ):
            raise ValueError("diagnostic reserve file identity changed")
        current = path.lstat()
        if (current.st_dev, current.st_ino, current.st_nlink) != (
            info.st_dev,
            info.st_ino,
            1,
        ):
            raise ValueError("diagnostic reserve path changed before release")
        # The descriptor pins the verified owned inode. A concurrent path
        # replacement must never cause another file to be deleted or truncated.
        os.ftruncate(stream.fileno(), 0)
        os.fsync(stream.fileno())
        after = os.fstat(stream.fileno())
        if (after.st_dev, after.st_ino, after.st_size) != (info.st_dev, info.st_ino, 0):
            raise ValueError("diagnostic reserve inode changed during release")
    return {
        **record,
        "status": "released",
        "allocated_bytes_before": info.st_blocks * 512,
        "allocated_bytes_after": after.st_blocks * 512,
        "payload_bytes_after": after.st_size,
    }


def collect(env):
    temporary, mode, run, attempt, suffix = run_identity(env)
    try:
        reserve = release_reserve(temporary, suffix)
    except (OSError, ValueError) as error:
        reserve = {"status": "failed", "error": f"{type(error).__name__}: {error}"}
    output = temporary / ("hia-native-diagnostics-" + suffix)
    output_failure = None
    try:
        output.mkdir(mode=0o700)
    except OSError as error:
        output_failure = error
    owners = temporary / ("hia-native-" + suffix)
    producer = temporary / ("hia-source-producer-" + suffix)
    patterns = [
        (temporary, "hia-native-disk-" + suffix + "-*.json"),
        (temporary, "hia-ndu-original-archives-" + suffix + ".json"),
        (temporary, "hia-original-sha2-" + suffix + "/preparation.json"),
        (temporary, "hia-original-sha2-" + suffix + "/admission/toolchain-*.json"),
        (owners, "summary.json"),
        (producer, "preparation.json"),
        (producer, "cold.json"),
        (producer, "cold.cold/qualification.json"),
        (owners, "logs/*.stderr"),
        (owners, "logs/*.stdout"),
        (owners, "reports/*.originals/native-*.stderr"),
        (owners, "reports/*.originals/native-*.started.json"),
        (owners, "reports/*.originals/native-*.completed.json"),
        (owners, "reports/*.originals/f0.json"),
        (owners, "reports/*.originals/codex_hia_*.json"),
        (owners, "reports/*.json"),
        (owners, "reports/*.jsonl"),
        (owners, "reports/*.xml"),
        (owners, "native/build.json"),
        (temporary, f"hia-native-{mode}-linux-sandbox-{run}-{attempt}.log"),
    ]
    rows, searches, seen, total = [], [], set(), 0
    for root, pattern in patterns:
        matches = list(itertools.islice(root.glob(pattern), ENTRY_LIMIT + 1))
        searches.append(
            {
                "root": root.name,
                "pattern": pattern,
                "matches_seen": len(matches),
                "enumeration_limited": len(matches) > ENTRY_LIMIT,
            }
        )
        for path in sorted(matches[:ENTRY_LIMIT]):
            relative = path.relative_to(temporary)
            if str(relative) in seen:
                continue
            seen.add(str(relative))
            if len(rows) == ENTRY_LIMIT:
                break
            row = {"path": str(relative)}
            rows.append(row)
            try:
                if any(
                    temporary.joinpath(*relative.parts[:n]).is_symlink()
                    for n in range(1, len(relative.parts) + 1)
                ):
                    row["omitted"] = "symbolic link"
                    continue
                with os.fdopen(
                    os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
                ) as stream:
                    before = os.fstat(stream.fileno())
                    row["bytes"] = before.st_size
                    if not stat.S_ISREG(before.st_mode):
                        row["omitted"] = "not a regular file"
                        continue
                    if (
                        before.st_size > FILE_LIMIT
                        or total + before.st_size > TOTAL_LIMIT
                    ):
                        row["omitted"] = "file or total byte limit"
                        continue
                    if output_failure is not None:
                        row.update(
                            omitted="output directory unavailable",
                            errno=output_failure.errno,
                        )
                        continue
                    raw = stream.read(FILE_LIMIT + 1)
                    after = os.fstat(stream.fileno())
                identity = lambda value: (
                    value.st_dev,
                    value.st_ino,
                    value.st_size,
                    value.st_mtime_ns,
                    value.st_ctime_ns,
                )
                if len(raw) != before.st_size or identity(before) != identity(after):
                    row["omitted"] = "changed during read"
                    continue
                destination = output / "files" / relative
                atomic_write(destination, raw)
                total += len(raw)
                row["sha256"] = hashlib.sha256(raw).hexdigest()
                row["copy"] = str(destination.relative_to(output))
            except OSError as error:
                row.update(omitted=type(error).__name__, errno=error.errno)
        if len(rows) == ENTRY_LIMIT:
            break
    try:
        source_revision = subprocess.check_output(
            [
                "git",
                "-C",
                str(Path(env["GITHUB_WORKSPACE"]) / "source"),
                "rev-parse",
                "--verify",
                "HEAD^{commit}",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()
    except (
        KeyError,
        OSError,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ):
        source_revision = None
    manifest = {
        "schema": "hia.native.diagnostics.v1",
        "consumer": mode,
        "source_revision": source_revision,
        "trigger_revision": env["GITHUB_SHA"],
        "complete_qualification_evidence": False,
        "file_byte_limit": FILE_LIMIT,
        "total_payload_byte_limit": TOTAL_LIMIT,
        "entry_limit": ENTRY_LIMIT,
        "entry_limit_reached": len(rows) == ENTRY_LIMIT,
        "copied_bytes": total,
        "searches": searches,
        "files": rows,
        "disk_reserve": reserve,
    }
    if output_failure is not None:
        manifest["output_directory_error"] = {
            "type": type(output_failure).__name__,
            "errno": output_failure.errno,
            "message": str(output_failure),
        }
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    if len(raw) > MANIFEST_LIMIT:
        raise ValueError("diagnostic manifest exceeds its 4 MiB bound")
    if output_failure is not None:
        print(
            "Diagnostic output directory unavailable: " + repr(output_failure),
            file=sys.stderr,
        )
        print(raw.decode(), end="")
        raise output_failure
    try:
        atomic_write(output / "manifest.json", raw)
    except OSError as error:
        # The job log remains an independent channel when the volume is full.
        print("Diagnostic manifest publication failed: " + repr(error), file=sys.stderr)
        print(raw.decode(), end="")
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("reserve", "collect"), default="collect")
    args = parser.parse_args()
    if args.phase == "reserve":
        print(json.dumps(reserve_space(dict(os.environ)), sort_keys=True))
        return
    manifest = collect(dict(os.environ))
    print(
        json.dumps(
            {
                "copied_bytes": manifest["copied_bytes"],
                "files_observed": len(manifest["files"]),
                "omitted_files": sum("omitted" in row for row in manifest["files"]),
            }
        )
    )


if __name__ == "__main__":
    main()
