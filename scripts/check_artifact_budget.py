#!/usr/bin/env python3
"""Bound new archive content even when it is split into small Git blobs."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath


DEFAULT_MAX_BYTES = 500 * 1024
CHUNK_SUFFIX = r"(?:\.part(?:[-_.]?\d+)?|\.\d{3,})"
ARTIFACT_SUFFIX = re.compile(
    rf"(?:\.(?:zip|tar|gz|tgz|bz2|tbz2|xz|txz|zst|tzst|7z|rar|bundle)|{CHUNK_SUFFIX})$",
    re.IGNORECASE,
)


def git(*args: str, input_bytes: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args], input=input_bytes, capture_output=True, check=True
    ).stdout


def tree_blobs(revision: str) -> dict[str, str]:
    tree = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{tree}}")
    records = git("ls-tree", "-r", "-z", tree.decode().strip())
    blobs = {}
    for record in records.split(b"\0"):
        if not record:
            continue
        metadata, path = record.split(b"\t", 1)
        _, kind, object_id = metadata.split()
        if kind == b"blob":
            blobs[os.fsdecode(path)] = object_id.decode("ascii")
    return blobs


def load_exceptions(path: Path) -> dict[str, dict]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Artifact exceptions must be a JSON array.")
    exceptions = {}
    for record in records:
        if not isinstance(record, dict) or set(record) != {
            "path",
            "bytes",
            "sha256",
            "reason",
        }:
            raise ValueError("Each exception requires path, bytes, sha256 and reason.")
        name = record["path"]
        if (
            not isinstance(name, str)
            or not name
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or name in exceptions
            or type(record["bytes"]) is not int
            or record["bytes"] < 0
            or not isinstance(record["sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", record["sha256"]) is None
            or not isinstance(record["reason"], str)
            or not record["reason"].strip()
        ):
            raise ValueError(f"Invalid or duplicate artifact exception: {name!r}")
        exceptions[name] = record
    return exceptions


def inspect_artifacts(
    base: str,
    head: str,
    exceptions: dict[str, dict],
) -> list[dict]:
    base_blobs, head_blobs = tree_blobs(base), tree_blobs(head)
    base_objects = set(base_blobs.values())
    head_artifacts = {
        p: oid for p, oid in head_blobs.items() if ARTIFACT_SUFFIX.search(p)
    }
    new_objects = defaultdict(list)
    for path, object_id in head_artifacts.items():
        if object_id not in base_objects:
            new_objects[object_id].append(path)
    if not new_objects:
        return []

    object_ids = sorted(set(head_artifacts.values()))
    metadata = git(
        "cat-file",
        "--batch-check=%(objectname) %(objecttype) %(objectsize)",
        input_bytes=("\n".join(object_ids) + "\n").encode("ascii"),
    ).splitlines()
    if len(metadata) != len(object_ids):
        raise ValueError("Incomplete Git blob metadata.")

    sizes = {}
    for object_id, line in zip(object_ids, metadata, strict=True):
        fields = line.decode("ascii").split()
        if len(fields) != 3 or fields[:2] != [object_id, "blob"]:
            raise ValueError(f"Unavailable artifact blob: {object_id}")
        sizes[object_id] = int(fields[2])

    approved_paths = set()
    digests = {}
    for path in sorted(exceptions.keys() & head_artifacts.keys()):
        object_id = head_artifacts[path]
        if object_id not in digests:
            digests[object_id] = hashlib.sha256(
                git("cat-file", "blob", object_id)
            ).hexdigest()
        expected = exceptions[path]
        if (
            expected["bytes"] != sizes[object_id]
            or expected["sha256"] != digests[object_id]
        ):
            raise ValueError(f"Artifact exception does not match its bytes: {path!r}")
        approved_paths.add(path)

    artifacts = []
    for object_id in sorted(new_objects):
        paths = sorted(new_objects[object_id])
        artifacts.append(
            {
                "blob": object_id,
                "paths": paths,
                "bytes": sizes[object_id],
                "exception_paths": [p for p in paths if p in approved_paths],
            }
        )
    return artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--exceptions", required=True, type=Path)
    args = parser.parse_args()
    if args.max_bytes < 0:
        parser.error("--max-bytes must be nonnegative")

    try:
        artifacts = inspect_artifacts(
            args.base, args.head, load_exceptions(args.exceptions)
        )
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Artifact budget could not be checked: {error}", file=sys.stderr)
        return 2

    total = sum(item["bytes"] for item in artifacts)
    exempt = sum(item["bytes"] for item in artifacts if item["exception_paths"])
    charged = total - exempt
    blocked = charged > args.max_bytes
    report = {
        "base": args.base,
        "head": args.head,
        "max_bytes": args.max_bytes,
        "new_artifact_objects": len(artifacts),
        "new_artifact_paths": sum(len(item["paths"]) for item in artifacts),
        "new_artifact_bytes": total,
        "exception_bytes": exempt,
        "charged_bytes": charged,
        "status": "blocked" if blocked else "passed",
        "artifacts": artifacts,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(
                "\n## Aggregate archive and chunk budget\n\n"
                f"New artifact content: `{total}` bytes in `{len(artifacts)}` blobs.\n\n"
                f"Exact-byte exceptions: `{exempt}` bytes. "
                f"Charged: `{charged}` / `{args.max_bytes}` bytes.\n\n"
                f"Result: **{report['status']}**. "
                "Existing base-tree content and byte-identical moves are not charged.\n"
            )
    if blocked:
        print(
            "New archives and chunks exceed the aggregate budget. Store large run "
            "outputs outside the source tree. An intentional checked-in artifact "
            "requires a path, byte count, SHA-256 and reason in the exception file.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
