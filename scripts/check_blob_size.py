#!/usr/bin/env python3

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict
from dataclasses import dataclass
from pathlib import Path


DEFAULT_MAX_BYTES = 500 * 1024
MAX_STEP_SUMMARY_BYTES = 128 * 1024


@dataclass(frozen=True)
class ChangedBlob:
    path: str
    size_bytes: int
    is_allowlisted: bool
    is_binary: bool


def run_git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def load_allowlist(path: Path) -> dict[str, str | None]:
    allowlist: dict[str, str | None] = {}
    for number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        expected_sha256 = None
        if line.startswith("sha256:"):
            parts = line.split(maxsplit=1)
            if (
                len(parts) != 2
                or re.fullmatch(r"sha256:[0-9a-f]{64}", parts[0]) is None
            ):
                raise ValueError(f"{path}:{number}: malformed SHA-256 asset pin")
            expected_sha256 = parts[0].removeprefix("sha256:")
            line = parts[1]
        if line in allowlist and allowlist[line] != expected_sha256:
            raise ValueError(f"{path}:{number}: conflicting asset entries for {line}")
        allowlist[line] = expected_sha256
    return allowlist


def is_blob_allowlisted(
    commit: str, path: str, allowlist: dict[str, str | None]
) -> bool:
    if path not in allowlist:
        return False
    expected_sha256 = allowlist[path]
    if expected_sha256 is None:
        return True
    data = subprocess.check_output(["git", "cat-file", "blob", f"{commit}:{path}"])
    return hashlib.sha256(data).hexdigest() == expected_sha256


def get_changed_paths(base: str, head: str) -> list[str]:
    output = run_git(
        "diff",
        "--name-only",
        "--diff-filter=AM",
        "--no-renames",
        "-z",
        base,
        head,
    )
    return [path for path in output.split("\0") if path]


def is_binary_change(base: str, head: str, path: str) -> bool:
    output = run_git(
        "diff",
        "--numstat",
        "--diff-filter=AM",
        "--no-renames",
        base,
        head,
        "--",
        path,
    ).strip()
    if not output:
        return False

    added, deleted, _ = output.split("\t", 2)
    return added == "-" and deleted == "-"


def blob_size(commit: str, path: str) -> int:
    return int(run_git("cat-file", "-s", f"{commit}:{path}").strip())


def collect_changed_blobs(
    base: str, head: str, allowlist: dict[str, str | None]
) -> list[ChangedBlob]:
    blobs: list[ChangedBlob] = []
    for path in get_changed_paths(base, head):
        blobs.append(
            ChangedBlob(
                path=path,
                size_bytes=blob_size(head, path),
                is_allowlisted=is_blob_allowlisted(head, path, allowlist),
                is_binary=is_binary_change(base, head, path),
            )
        )
    return blobs


def format_kib(size_bytes: int) -> str:
    return f"{size_bytes / 1024:.1f} KiB"


def write_full_report(
    report_path: Path | None,
    base: str,
    head: str,
    max_bytes: int,
    blobs: list[ChangedBlob],
    violations: list[ChangedBlob],
) -> None:
    if report_path is None:
        return
    report = {
        "schema_version": 1,
        "base": base,
        "head": head,
        "max_bytes": max_bytes,
        "changed_file_count": len(blobs),
        "violation_count": len(violations),
        "violations": [asdict(blob) for blob in violations],
        "blobs": [asdict(blob) for blob in blobs],
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def write_step_summary(
    max_bytes: int,
    blobs: list[ChangedBlob],
    violations: list[ChangedBlob],
) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return

    allowlisted = [blob for blob in blobs if blob.is_allowlisted]
    exceptions = violations + [
        blob for blob in allowlisted if blob.size_bytes > max_bytes
    ]
    lines = [
        "## Blob Size Policy",
        "",
        f"Default max: `{max_bytes}` bytes ({format_kib(max_bytes)})",
        f"Changed files checked: `{len(blobs)}`",
        f"Violations: `{len(violations)}`",
        f"Allowlisted changed files: `{len(allowlisted)}`",
        "",
        "The complete per-file inventory is in the blob-size-policy JSON artifact "
        "and the command log.",
        "",
    ]
    if not blobs:
        lines.append("No changed files were detected.")
    elif not exceptions:
        lines.append("All changed files meet the configured size limit.")
    else:
        lines.extend(
            [
                "| Path | Kind | Size | Status |",
                "| --- | --- | ---: | --- |",
            ]
        )
        used_bytes = len("\n".join(lines).encode("utf-8"))
        omitted = 0
        for blob in exceptions:
            status = "allowlisted" if blob.is_allowlisted else "blocked"
            kind = "binary" if blob.is_binary else "non-binary"
            row = (
                f"| `{blob.path}` | {kind} | `{blob.size_bytes}` bytes "
                f"({format_kib(blob.size_bytes)}) | {status} |"
            )
            row_bytes = len(row.encode("utf-8")) + 1
            # Reserve room for the omission count and trailing newline.
            if used_bytes + row_bytes > MAX_STEP_SUMMARY_BYTES - 1024:
                omitted += 1
                continue
            lines.append(row)
            used_bytes += row_bytes
        if omitted:
            lines.extend(
                [
                    "",
                    f"{omitted} further exception rows are retained in the full artifact.",
                ]
            )
    lines.append("")
    Path(summary_path).write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fail if changed blobs exceed the configured size budget."
    )
    parser.add_argument(
        "--base", required=True, help="Base git revision to diff against."
    )
    parser.add_argument("--head", required=True, help="Head git revision to inspect.")
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=DEFAULT_MAX_BYTES,
        help=f"Maximum allowed blob size in bytes. Default: {DEFAULT_MAX_BYTES}.",
    )
    parser.add_argument(
        "--allowlist",
        type=Path,
        required=True,
        help="Exact paths, optionally prefixed with sha256:<digest>, one per line.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Write the complete source-bound blob inventory as a JSON artifact.",
    )
    args = parser.parse_args()

    try:
        allowlist = load_allowlist(args.allowlist)
    except ValueError as error:
        parser.error(str(error))
    blobs = collect_changed_blobs(args.base, args.head, allowlist)
    violations = [
        blob
        for blob in blobs
        if blob.size_bytes > args.max_bytes and not blob.is_allowlisted
    ]

    write_full_report(
        args.report, args.base, args.head, args.max_bytes, blobs, violations
    )
    write_step_summary(args.max_bytes, blobs, violations)

    if not blobs:
        print("No changed files were detected.")
        return 0

    print(
        f"Checked {len(blobs)} changed file(s) against the {args.max_bytes}-byte limit."
    )
    for blob in blobs:
        status = "allowlisted" if blob.is_allowlisted else "ok"
        if blob in violations:
            status = "blocked"
        kind = "binary" if blob.is_binary else "non-binary"
        print(
            f"- {blob.path}: {blob.size_bytes} bytes ({format_kib(blob.size_bytes)}) [{kind}, {status}]"
        )

    if violations:
        print("\nFile(s) exceed the configured limit:")
        for blob in violations:
            print(f"- {blob.path}: {blob.size_bytes} bytes > {args.max_bytes} bytes")
        print(
            "\nIf one of these is a real checked-in asset we want to keep, add its "
            "repo-relative path to .github/blob-size-allowlist.txt. Otherwise, "
            "shrink it or keep it out of git."
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
