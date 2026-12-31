#!/usr/bin/env python3
"""Copy existing Bazel test diagnostics without running Bazel or interpreting results."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 512 * 1024 * 1024
MAX_FILES = 10000


def linked_directory(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & 0x400
    )


def copy_log(source, destination, base, remaining_bytes):
    resolved = source.resolve(strict=True)
    if not resolved.is_relative_to(base):
        raise ValueError("test_log_outside_configured_output_base")
    before = resolved.stat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("test_log_not_regular")
    if before.st_size > min(MAX_FILE_BYTES, remaining_bytes):
        raise ValueError("diagnostic_byte_limit_no_truncation")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".partial")
    digest = hashlib.sha256()
    copied = 0
    try:
        with resolved.open("rb") as src, partial.open("xb") as dst:
            opened = os.fstat(src.fileno())
            while block := src.read(1024 * 1024):
                copied += len(block)
                if copied > min(MAX_FILE_BYTES, remaining_bytes):
                    raise ValueError("diagnostic_byte_limit_no_truncation")
                dst.write(block)
                digest.update(block)
            after = os.fstat(src.fileno())
        final_path = source.resolve(strict=True)
        final = final_path.stat()
        signatures = {
            (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
            for info in (before, opened, after, final)
        }
        if final_path != resolved or len(signatures) != 1 or copied != before.st_size:
            raise ValueError("test_log_changed_during_capture")
        partial.rename(destination)
    except (OSError, ValueError):
        partial.unlink(missing_ok=True)
        raise
    return {
        "source": str(source),
        "resolved_source": str(resolved),
        "bytes": copied,
        "sha256": digest.hexdigest(),
    }


def capture(bazel_output_base, runner_temp, build_outcome, prior_status, context):
    runner_temp = runner_temp.resolve(strict=True)
    output = runner_temp / "bazel-execution-logs"
    output.mkdir(exist_ok=True)
    if linked_directory(output):
        raise ValueError("artifact_directory_is_link_or_reparse_point")
    output = output / "test-evidence"
    output.mkdir()  # A repeated capture cannot overwrite earlier diagnostics.
    manifest = {
        "schema_version": 1,
        "classification": "DIAGNOSTIC_ONLY",
        "result_interpretation": "NOT_PERFORMED",
        "current_invocation_membership": "NOT_ESTABLISHED",
        "build_step_outcome": build_outcome,
        "job_status_before_capture": prior_status,
        "github_context": context,
        "configured_output_base": str(bazel_output_base),
        "capture_status": "INCOMPLETE",
        "limits": {
            "file_bytes": MAX_FILE_BYTES,
            "total_bytes": MAX_TOTAL_BYTES,
            "files": MAX_FILES,
            "truncation": False,
        },
        "testlog_roots": [],
        "files": {},
        "errors": [],
    }
    try:
        base = bazel_output_base.resolve(strict=True)
        if output.is_relative_to(base):
            raise ValueError("artifact_directory_inside_bazel_output")
        manifest["resolved_output_base"] = str(base)
        roots = set()
        for root in sorted((base / "execroot").glob("*/bazel-out/*/testlogs")):
            resolved = root.resolve(strict=True)
            if not resolved.is_relative_to(base) or not resolved.is_dir():
                manifest["errors"].append(
                    {
                        "source": str(root),
                        "error": "testlog_root_outside_output_or_not_directory",
                    }
                )
                continue
            roots.add(resolved)
        manifest["testlog_roots"] = [str(root) for root in sorted(roots)]
        total = 0
        attempted = 0

        def walk_error(error):
            manifest["errors"].append(
                {"source": str(error.filename), "error": type(error).__name__}
            )

        for root in sorted(roots):
            for directory, dirs, names in os.walk(
                root, followlinks=False, onerror=walk_error
            ):
                for name in sorted(dirs):
                    path = Path(directory) / name
                    try:
                        if linked_directory(path):
                            dirs.remove(name)
                            manifest["errors"].append(
                                {
                                    "source": str(path),
                                    "error": "nested_directory_link_not_followed",
                                }
                            )
                    except OSError as error:
                        dirs.remove(name)
                        walk_error(error)
                for name in sorted(names):
                    path = Path(directory) / name
                    is_attempt = path.parent.name == "test_attempts" and re.fullmatch(
                        r"attempt_[0-9]+\.(log|xml)", name
                    )
                    if name not in {"test.log", "test.xml"} and not is_attempt:
                        continue
                    attempted += 1
                    relative = path.relative_to(base)
                    if attempted > MAX_FILES:
                        raise ValueError("diagnostic_file_count_limit")
                    try:
                        record = copy_log(
                            path,
                            output / "files" / relative,
                            base,
                            MAX_TOTAL_BYTES - total,
                        )
                        manifest["files"][relative.as_posix()] = record
                        total += record["bytes"]
                    except (OSError, ValueError) as error:
                        manifest["errors"].append(
                            {
                                "source": str(path),
                                "error": str(error)
                                if isinstance(error, ValueError)
                                else type(error).__name__,
                            }
                        )
        manifest["captured_bytes"] = total
        manifest["candidate_files"] = attempted
        if not attempted:
            manifest["errors"].append({"error": "no_existing_test_logs_or_xml"})
        if not manifest["errors"]:
            manifest["capture_status"] = "COMPLETE"
    except (OSError, ValueError) as error:
        manifest["errors"].append(
            {
                "error": str(error)
                if isinstance(error, ValueError)
                else type(error).__name__
            }
        )
    with (output / "manifest.json").open("x", encoding="utf-8") as destination:
        json.dump(manifest, destination, indent=2, sort_keys=True)
        destination.write("\n")
    if manifest["capture_status"] != "COMPLETE":
        print(
            "Bazel test diagnostic capture is incomplete; see test-evidence/manifest.json.",
            file=sys.stderr,
        )
        return 1
    print(f"Captured {len(manifest['files'])} existing Bazel test diagnostic files.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build-outcome",
        required=True,
        choices=["success", "failure", "skipped", "cancelled"],
    )
    parser.add_argument(
        "--prior-status", required=True, choices=["success", "failure", "cancelled"]
    )
    args = parser.parse_args()
    try:
        return capture(
            Path(os.environ["BAZEL_OUTPUT_BASE"]),
            Path(os.environ["RUNNER_TEMP"]),
            args.build_outcome,
            args.prior_status,
            {
                name: os.environ.get(name)
                for name in (
                    "GITHUB_SHA",
                    "GITHUB_RUN_ID",
                    "GITHUB_RUN_ATTEMPT",
                    "GITHUB_JOB",
                )
            },
        )
    except (OSError, ValueError, KeyError) as error:
        print(
            f"Bazel test diagnostic capture could not start: {type(error).__name__}.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
