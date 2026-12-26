#!/usr/bin/env python3
"""Build an exact-source AuthBus receipt without changing the checkout.

Actual GitHub job conclusions remain authoritative. Missing, skipped, failed or
cancelled inputs cannot become successful merely because an artifact uploaded.
Artifact files are read through one bounded descriptor beneath the runner-owned
evidence directory; their contents and named identities must remain unchanged.
"""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

REQUIRED_STEPS = (
    "format",
    "receipt_tests",
    "authbus",
    "clippy",
    "latency",
    "evidence",
    "bao",
    "agentd",
    "clean",
)
REQUIRED_FILES = (
    "source-sha.txt",
    "source-tree.txt",
    "toolchain.txt",
    "format.log",
    "receipt-tests.log",
    "authbus-tests.log",
    "authbus-clippy.log",
    "owner-latency.json",
    "owner-peak-rss.txt",
    "evidence-tests.log",
    "bao-tests.log",
    "agentd-tests.log",
    "unchanged-source.log",
)
MAX_EVIDENCE_BYTES = 256 * 1024 * 1024


def file_identity(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def read_artifact(path, *, limit=MAX_EVIDENCE_BYTES, capture=False):
    """Return a digest and optional bytes from one stable, bounded regular file."""
    path = Path(path)
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        return None
    parent_fd = None
    descriptor = None
    try:
        common = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        parent_fd = os.open(path.parent, common | os.O_DIRECTORY)
        parent = os.fstat(parent_fd)
        descriptor = os.open(
            path.name, common | getattr(os, "O_NONBLOCK", 0), dir_fd=parent_fd
        )
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= limit:
            return None
        digest = hashlib.sha256()
        observed = 0
        captured = []
        while chunk := os.read(descriptor, 1024 * 1024):
            observed += len(chunk)
            if observed > limit:
                return None
            digest.update(chunk)
            if capture:
                captured.append(chunk)
        after = os.fstat(descriptor)
        named = os.stat(path.name, dir_fd=parent_fd, follow_symlinks=False)
        named_parent = os.stat(path.parent, follow_symlinks=False)
        if (
            observed != before.st_size
            or file_identity(before) != file_identity(after)
            or file_identity(before) != file_identity(named)
            or not stat.S_ISDIR(named_parent.st_mode)
            or (parent.st_dev, parent.st_ino)
            != (named_parent.st_dev, named_parent.st_ino)
        ):
            return None
        return (
            {"bytes": observed, "sha256": digest.hexdigest()},
            b"".join(captured) if capture else None,
        )
    except OSError:
        return None
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if parent_fd is not None:
            os.close(parent_fd)


def sha256_file(path):
    """Hash one bounded regular artifact, rejecting missing or changing files."""
    snapshot = read_artifact(path)
    return snapshot[0] if snapshot is not None else None


def valid_oid(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def valid_artifact(value):
    return (
        isinstance(value, dict)
        and type(value.get("bytes")) is int
        and 0 < value["bytes"] <= MAX_EVIDENCE_BYTES
        and isinstance(value.get("sha256"), str)
        and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None
    )


def build_receipt(
    source_sha, source_tree, recorded_sha, recorded_tree, steps, artifacts
):
    """Pure fail-closed classification; the caller supplies observed identities."""
    blockers = []
    identity_matches = (
        valid_oid(source_sha)
        and valid_oid(source_tree)
        and source_sha == recorded_sha
        and source_tree == recorded_tree
    )
    if not identity_matches:
        blockers.append("source_identity_mismatch_or_missing")
    outcomes = {}
    for name in REQUIRED_STEPS:
        observed = steps.get(name, {})
        if not isinstance(observed, dict):
            observed = {}
        outcome = observed.get("outcome", "not_recorded")
        conclusion = observed.get("conclusion", "not_recorded")
        outcomes[name] = {"outcome": outcome, "conclusion": conclusion}
        if outcome != "success" or conclusion != "success":
            blockers.append("step_not_successful:" + name)
    for name in REQUIRED_FILES:
        if not valid_artifact(artifacts.get(name)):
            blockers.append("evidence_missing_or_invalid:" + name)
    return {
        "schema_version": 1,
        "scope": "AuthBus immutable macOS candidate verification",
        "source": {"sha": source_sha, "tree": source_tree},
        "recorded_source": {"sha": recorded_sha, "tree": recorded_tree},
        "identity_matches": identity_matches,
        "steps": outcomes,
        "artifacts": artifacts,
        "candidate_verified": not blockers,
        "blockers": blockers,
        "production_approval": "not assessed by this workflow",
    }


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def snapshot_identity(snapshot):
    if snapshot is None:
        return None
    try:
        return snapshot[1].decode("ascii").strip()
    except (AttributeError, UnicodeDecodeError):
        return None


def read_identity(directory, name):
    return snapshot_identity(read_artifact(directory / name, limit=128, capture=True))


def main(argv=None, environ=None):
    environment = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args(argv)
    root = Path(git("rev-parse", "--show-toplevel")).resolve()
    directory = args.directory.resolve(strict=True)
    if directory == root or root in directory.parents:
        parser.error("evidence must be outside the checkout")
    steps = json.loads(environment.get("AUTHBUS_STEPS_JSON", "{}"))
    if not isinstance(steps, dict):
        parser.error("AUTHBUS_STEPS_JSON must contain the GitHub steps object")
    identity_names = {"source-sha.txt", "source-tree.txt"}
    snapshots = {
        name: read_artifact(
            directory / name,
            limit=128 if name in identity_names else MAX_EVIDENCE_BYTES,
            capture=name in identity_names,
        )
        for name in REQUIRED_FILES
    }
    artifacts = {
        name: snapshot[0] if snapshot is not None else None
        for name, snapshot in snapshots.items()
    }
    receipt = build_receipt(
        git("rev-parse", "HEAD"),
        git("rev-parse", "HEAD^{tree}"),
        snapshot_identity(snapshots["source-sha.txt"]),
        snapshot_identity(snapshots["source-tree.txt"]),
        steps,
        artifacts,
    )
    expected_sha = environment.get("AUTHBUS_EXPECTED_SOURCE_SHA")
    receipt["expected_source_sha"] = expected_sha
    if not valid_oid(expected_sha) or expected_sha != receipt["source"]["sha"]:
        receipt["blockers"].append("expected_source_sha_mismatch_or_missing")
        receipt["candidate_verified"] = False
    receipt["run"] = {
        "repository": environment.get("GITHUB_REPOSITORY"),
        "id": environment.get("GITHUB_RUN_ID"),
        "attempt": environment.get("GITHUB_RUN_ATTEMPT"),
        "runner_os": environment.get("RUNNER_OS"),
        "runner_arch": environment.get("RUNNER_ARCH"),
        "github_event_sha": environment.get("GITHUB_SHA"),
    }
    receipt["recorded_at_utc"] = datetime.datetime.now(
        datetime.timezone.utc
    ).isoformat()
    target = directory / "verification-manifest.json"
    target.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["candidate_verified"] else 1


if __name__ == "__main__":
    sys.exit(main())
