#!/usr/bin/env python3
"""Bind an explicitly approved external harness to one fresh qualification run.

This entry point neither supplies an issuer nor creates a qualification receipt.
The protected environment administers the root-owned harness and admission policy.
"""

import argparse
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import time

if __package__:
    from .runtime_codex_evidence import EvidenceError, canonical, digest, hex_digest
    from .runtime_codex_qualification import expected_context, validate_candidate
    from .runtime_codex_target_host_receipt import (
        CLOCK_SKEW_MS,
        MAX_REQUEST_AGE_MS,
        REQUEST_SCHEMA,
        load_policy,
        verify_request,
    )
else:
    from runtime_codex_evidence import EvidenceError, canonical, digest, hex_digest
    from runtime_codex_qualification import expected_context, validate_candidate
    from runtime_codex_target_host_receipt import (
        CLOCK_SKEW_MS,
        MAX_REQUEST_AGE_MS,
        REQUEST_SCHEMA,
        load_policy,
        verify_request,
    )


def prepare_request(
    output: Path, source: str, tree: str, harness: str, prefix: str, run: dict
) -> str:
    request = {
        "schema": REQUEST_SCHEMA,
        "sourceSha": hex_digest(source, "source", 40),
        "sourceTree": hex_digest(tree, "source tree", 40),
        "harnessSha256": hex_digest(harness, "harness"),
        "canaryOperationPrefix": prefix,
        "nonceSha256": digest(secrets.token_bytes(32)),
        "requestedAtUnixMs": time.time_ns() // 1_000_000,
        "workflowRun": run,
    }
    raw = canonical(request) + b"\n"
    with output.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    expected = digest(raw)
    verify_request(output, expected)
    return expected


def open_harness(path: Path, expected: str) -> int:
    """Keep the approved inode open through exec; require trusted parent paths."""
    if not path.is_absolute() or not path.parts[1:] or ".." in path.parts:
        raise EvidenceError("harness must have an absolute canonical path")
    descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for index, part in enumerate(path.parts[1:]):
            parent = os.fstat(descriptor)
            if parent.st_uid != 0 or parent.st_mode & 0o022:
                raise EvidenceError(
                    "harness parent is not exclusively root-administered"
                )
            last = index == len(path.parts[1:]) - 1
            child = os.open(
                part,
                os.O_RDONLY
                | os.O_CLOEXEC
                | os.O_NOFOLLOW
                | os.O_NONBLOCK
                | (0 if last else os.O_DIRECTORY),
                dir_fd=descriptor,
            )
            os.close(descriptor)
            descriptor = child
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or before.st_uid != 0
            or before.st_mode & 0o022
            or not before.st_mode & stat.S_IXUSR
        ):
            raise EvidenceError(
                "harness must be a root-owned executable with one link and no group/world writes"
            )
        if before.st_size > 16 * 1024 * 1024:
            raise EvidenceError("harness exceeds its approved byte bound")
        raw = bytearray()
        while len(raw) <= 16 * 1024 * 1024:
            block = os.read(descriptor, 65536)
            if not block:
                break
            raw.extend(block)
        after = os.fstat(descriptor)
        fields = (
            "st_dev",
            "st_ino",
            "st_size",
            "st_mtime_ns",
            "st_ctime_ns",
            "st_nlink",
            "st_mode",
            "st_uid",
            "st_gid",
        )
        if (
            len(raw) != before.st_size
            or any(getattr(before, name) != getattr(after, name) for name in fields)
            or digest(raw) != hex_digest(expected, "approved harness")
        ):
            raise EvidenceError(
                "external harness bytes changed or differ from approval"
            )
        os.lseek(descriptor, 0, os.SEEK_SET)
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def execute_harness(
    path: Path,
    request_path: Path,
    request_digest: str,
    policy_path: Path,
    policy_digest: str,
    evidence: Path,
    confirmation: str,
    source_root: Path,
) -> None:
    if confirmation != "RUN_REAL_RUNTIME_CODEX_EFFECTS":
        raise EvidenceError("explicit external-effect confirmation is required")
    request = verify_request(request_path, request_digest)
    policy = load_policy(policy_path, policy_digest)
    if policy["harnessSha256"] != request["harnessSha256"]:
        raise EvidenceError("external policy does not approve this harness")
    now = time.time_ns() // 1_000_000
    if (
        not now - MAX_REQUEST_AGE_MS
        <= request["requestedAtUnixMs"]
        <= now + CLOCK_SKEW_MS
    ):
        raise EvidenceError("qualification request is stale or in the future")
    if not evidence.is_absolute() or evidence.exists():
        raise EvidenceError(
            "each harness run requires a new absolute evidence directory"
        )
    source_root = source_root.resolve(strict=True)
    validate_candidate(
        source_root,
        expected_context(
            "exact-head",
            request["sourceSha"],
            request["sourceTree"],
            None,
            request["sourceSha"],
            request["sourceTree"],
            request["workflowRun"]["runId"],
            request["workflowRun"]["runAttempt"],
        ),
    )
    descriptor = open_harness(path, request["harnessSha256"])
    try:
        evidence.mkdir(mode=0o700)
        argv = [
            str(path),
            "--source-root",
            str(source_root),
            "--source-sha",
            request["sourceSha"],
            "--source-tree",
            request["sourceTree"],
            "--harness-sha256",
            request["harnessSha256"],
            "--canary-operation-prefix",
            request["canaryOperationPrefix"],
            "--request",
            str(request_path),
            "--request-sha256",
            request_digest,
            "--policy",
            str(policy_path),
            "--policy-sha256",
            policy_digest,
            "--nonce-sha256",
            request["nonceSha256"],
            "--evidence-root",
            str(evidence),
            "--receipt",
            str(evidence / "receipt.json"),
        ]
        # The independent harness owns its dependencies. Do not let this source
        # checkout or inherited loader overrides substitute its interpreter/modules.
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("LD_", "DYLD_", "PYTHON"))
            and key
            not in {
                "BASH_ENV",
                "ENV",
                "PERL5LIB",
                "PERL5OPT",
                "RUBYLIB",
                "RUBYOPT",
                "NODE_OPTIONS",
            }
        }
        environment["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
        environment["PYTHONSAFEPATH"] = "1"
        os.chdir(path.parent)
        # An inherited descriptor also supports a root-administered shebang
        # harness. The executed object is this verified inode, not a later path lookup.
        os.set_inheritable(descriptor, True)
        now = time.time_ns() // 1_000_000
        if (
            not now - MAX_REQUEST_AGE_MS
            <= request["requestedAtUnixMs"]
            <= now + CLOCK_SKEW_MS
        ):
            raise EvidenceError(
                "qualification request expired during harness preparation"
            )
        os.execve(descriptor, argv, environment)
    finally:
        os.close(descriptor)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare-request")
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--source-sha", required=True)
    prepare.add_argument("--source-tree", required=True)
    prepare.add_argument("--harness-sha256", required=True)
    prepare.add_argument("--canary-operation-prefix", required=True)
    prepare.add_argument("--repository", required=True)
    prepare.add_argument("--run-id", required=True)
    prepare.add_argument("--run-attempt", required=True)
    prepare.add_argument("--job", required=True)
    prepare.add_argument("--workflow-sha", required=True)
    execute = commands.add_parser("run-harness")
    execute.add_argument("--harness", type=Path, required=True)
    execute.add_argument("--request", type=Path, required=True)
    execute.add_argument("--request-sha256", required=True)
    execute.add_argument("--policy", type=Path, required=True)
    execute.add_argument("--policy-sha256", required=True)
    execute.add_argument("--evidence-root", type=Path, required=True)
    execute.add_argument("--confirmation", required=True)
    execute.add_argument("--source-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare-request":
            value = prepare_request(
                args.output,
                args.source_sha,
                args.source_tree,
                args.harness_sha256,
                args.canary_operation_prefix,
                {
                    "repository": args.repository,
                    "runId": args.run_id,
                    "runAttempt": args.run_attempt,
                    "job": args.job,
                    "workflowSha": args.workflow_sha,
                },
            )
            print(value)
        else:
            execute_harness(
                args.harness,
                args.request,
                args.request_sha256,
                args.policy,
                args.policy_sha256,
                args.evidence_root,
                args.confirmation,
                args.source_root,
            )
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"runtime.codex external harness rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
