"""Execute learning.artifacts' ten exact-source repository qualification tasks.

The shared execution owner supplies actual command records and complete logs.
Their checksums bind retained evidence; they are not independent attestations,
target-host durability qualification, or authority to activate or release.
"""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import runtime_codex_qualification as shared
    from .runtime_codex_evidence import (
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        inventory_entry,
        json_bytes,
        load_json,
        read_beneath,
        verify_entry,
    )
else:
    import runtime_codex_qualification as shared
    from runtime_codex_evidence import (
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        inventory_entry,
        json_bytes,
        load_json,
        read_beneath,
        verify_entry,
    )

SCHEMA = "hepta.learning-artifacts-exact-head-qualification.v2"
PACKAGE = "codex-hepta-learning-artifacts"
CRATE_ROOT = "codex-rs/hepta-learning-artifacts"
QualificationError = shared.QualificationError
CommandSpec = shared.CommandSpec
FILTERED_TASKS = (
    (
        "security",
        "storage::tests::current_head_witness_rejects_stale_or_tampered_receipts",
    ),
    ("property", "storage::tests::concurrent_creation_has_exactly_one_winner"),
    (
        "boundary_sequence",
        "publication::tests::art_07_publication_requires_ordered_durable_phases_before_ack",
    ),
    (
        "service_e2e",
        "owner_service::tests::named_owner_service_publishes_retries_and_reopens_from_current_head",
    ),
    (
        "read_boundary",
        "storage::tests::snapshot_reopens_exact_history_and_revoked_ancestors",
    ),
    (
        "write_atomicity",
        "storage::tests::bytes_appearing_after_atomic_creation_are_indeterminate",
    ),
    (
        "snapshot_fallback",
        "storage::tests::every_truncation_and_wrong_external_witness_rejects_without_repair",
    ),
)
REQUIRED_TASKS = (
    "build",
    "strict_clippy",
    "owner_regression",
    *(name for name, _ in FILTERED_TASKS),
)
SOURCE_FILES = (
    "codex-rs/Cargo.toml",
    "codex-rs/Cargo.lock",
    "codex-rs/rust-toolchain.toml",
    "codex-rs/.config/nextest.toml",
    "codex-rs/hepta-agentd/src/cognitive_ranker.rs",
    "docs/modules/learning.artifacts/IMPLEMENTATION_MAP.json",
    "docs/modules/learning.artifacts/TECHNICAL.md",
    "qualification/learning-artifacts/STATUS.json",
    ".github/workflows/blocking-ci.yml",
    "justfile",
    "scripts/run-nextest.py",
    "scripts/hepta_ci_exec.py",
    "scripts/hepta_ci_runtime_binaries.py",
    "scripts/hepta_ci_scope.py",
    ".github/scripts/check_ci_results.py",
    "scripts/runtime_codex_evidence.py",
    "scripts/runtime_codex_qualification.py",
    "scripts/hepta-learning-artifacts-qualification.py",
    "scripts/hepta_learning_artifacts_qualification.py",
    "scripts/hepta_learning_artifacts_claims.py",
    "scripts/hepta-lane-e-closure.py",
)
FALSE_CLAIMS = (
    "targetHostDurabilityQualified",
    "productExecutionProved",
    "referenceCliQualified",
    "networkListenerQualified",
    "independentAcceptance",
    "activation",
    "promotion",
    "release",
)


def command_plan() -> tuple[CommandSpec, ...]:
    """Preserve every source task; service_e2e is an in-process owner test."""
    return (
        CommandSpec(
            "build",
            ("cargo", "check", "--locked", "-p", PACKAGE, "--all-targets"),
            3600,
        ),
        CommandSpec(
            "strict_clippy",
            (
                "cargo",
                "clippy",
                "--locked",
                "-p",
                PACKAGE,
                "--all-targets",
                "--",
                "-D",
                "warnings",
            ),
            3600,
        ),
        CommandSpec(
            "owner_regression", ("just", "test", "--locked", "-p", PACKAGE), 1800, 1
        ),
        *(
            CommandSpec(
                name,
                (
                    "just",
                    "test",
                    "--locked",
                    "-p",
                    PACKAGE,
                    "-E",
                    f"test(={selector})",
                    "--test-threads=1",
                ),
                600,
                1,
            )
            for name, selector in FILTERED_TASKS
        ),
    )


def context(source: str, tree: str, run_id: str, run_attempt: str) -> dict:
    return shared.expected_context(
        "exact-head", source, tree, None, source, tree, run_id, run_attempt
    )


def validate_context(expected: dict) -> None:
    exact_object(
        expected,
        {
            "mode",
            "sourceSha",
            "sourceTree",
            "baseSha",
            "candidateSha",
            "candidateTree",
            "runId",
            "runAttempt",
        },
        "learning qualification context",
    )
    if expected != context(
        expected["sourceSha"],
        expected["sourceTree"],
        expected["runId"],
        expected["runAttempt"],
    ):
        raise QualificationError(
            "learning qualification requires this exact source head and workflow run"
        )


def source_objects(root: Path) -> list[dict]:
    """Bind every tracked crate file and the exact caller/contract/CI inputs."""
    listing = subprocess.check_output(
        [
            "git",
            "--no-replace-objects",
            "-C",
            str(root),
            "ls-tree",
            "-r",
            "-z",
            "HEAD",
            "--",
            CRATE_ROOT,
        ],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    )
    crate_files = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, _blob = metadata.decode("ascii").split()
        if mode not in {"100644", "100755"} or kind != "blob":
            raise QualificationError(
                "crate source contains a non-regular tracked input"
            )
        crate_files.append(raw_path.decode("utf-8"))
    if not crate_files:
        raise QualificationError(
            "the complete learning.artifacts source tree is missing"
        )
    result = []
    for relative in sorted(set(crate_files) | set(SOURCE_FILES)):
        data = read_beneath(root, relative)
        blob = hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest()
        if shared.git(root, "rev-parse", f"HEAD:{relative}") != blob:
            raise QualificationError(
                "compiled source bytes differ from their committed blob"
            )
        result.append(
            {
                "path": relative,
                "bytes": len(data),
                "sha256": digest(data),
                "gitObject": blob,
            }
        )
    return result


def claims(passed: bool) -> dict:
    return {"sourceQualification": passed, **dict.fromkeys(FALSE_CLAIMS, False)}


def exact_tests(spec: CommandSpec) -> int | None:
    return 1 if spec.name in dict(FILTERED_TASKS) else None


def verify_task(
    evidence: Path,
    entry: dict,
    spec: CommandSpec,
    expected: dict,
    before: dict,
    checkout: Path,
) -> None:
    shared.verify_record(evidence, entry, spec, expected, before, checkout)
    record = json_bytes(verify_entry(evidence, entry, MAX_JSON_BYTES))
    if exact_tests(spec) is not None and record["observed_passed_tests"] != 1:
        raise QualificationError(
            "the exact named regression did not execute exactly once"
        )


def run(root: Path, output: Path, expected: dict) -> int:
    validate_context(expected)
    root = root.resolve(strict=True)
    if not output.is_absolute() or output.resolve().is_relative_to(root):
        raise QualificationError("qualification evidence must be outside the checkout")
    before = shared.validate_candidate(root, expected)
    sources = source_objects(root)
    output.parent.mkdir(parents=True, exist_ok=False)
    receipt = {
        "schema": SCHEMA,
        "module": "learning.artifacts",
        "context": expected,
        "checkoutRoot": str(root),
        "evidenceRoot": str(output.parent),
        "before": before,
        "after": None,
        "sourceObjects": sources,
        "commands": [],
        "serviceBoundary": "in_process_owner_api",
        "status": "running",
        "claims": claims(False),
        "error": None,
    }
    shared.write_receipt(output, receipt)
    environment = {
        **os.environ,
        "SOURCE_SHA": expected["sourceSha"],
        "TESTED_SHA": expected["candidateSha"],
        "BASE_SHA": "",
        "HEPTA_CI_LANE": "source-head",
        "GITHUB_RUN_ID": expected["runId"],
        "GITHUB_RUN_ATTEMPT": expected["runAttempt"],
        "GITHUB_JOB": "exact-head",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    try:
        for index, spec in enumerate(command_plan()):
            if shared.validate_candidate(root, expected) != before:
                raise QualificationError("source changed between qualification tasks")
            record = output.parent / f"{index:02}-{spec.name}.json"
            command = [
                sys.executable,
                str(root / "scripts/hepta_ci_exec.py"),
                "--output",
                str(record),
                "--minimum-tests",
                str(spec.minimum_tests),
                "--timeout-seconds",
                str(spec.timeout_seconds),
                "--",
                *spec.argv,
            ]
            process = subprocess.run(
                command, cwd=root / "codex-rs", env=environment, check=False
            )
            entry = inventory_entry(output.parent, record.name, MAX_JSON_BYTES)
            receipt["commands"].append(
                {
                    "name": spec.name,
                    "argv": list(spec.argv),
                    "timeoutSeconds": spec.timeout_seconds,
                    "minimumTests": spec.minimum_tests,
                    "exactTests": exact_tests(spec),
                    "record": entry,
                }
            )
            shared.write_receipt(output, receipt)
            if process.returncode:
                raise QualificationError(
                    f"required qualification task failed: {spec.name}"
                )
            verify_task(output.parent, entry, spec, expected, before, root)
        receipt["after"] = shared.validate_candidate(root, expected)
        if receipt["after"] != before or source_objects(root) != sources:
            raise QualificationError(
                "source identity or bytes changed during qualification"
            )
        receipt["status"] = "passed"
        receipt["claims"] = claims(True)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt["status"] = "failed"
        receipt["claims"] = claims(False)
        receipt["error"] = str(error)
        receipt["after"] = shared.identity(root)
    finally:
        shared.write_receipt(output, receipt)
    if receipt["status"] != "passed":
        return 1
    try:
        verify_receipt(root, output, expected)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt.update(status="failed", claims=claims(False), error=str(error))
        shared.write_receipt(output, receipt)
        return 1
    return 0


def verify_receipt(root: Path, path: Path, expected: dict) -> None:
    validate_context(expected)
    root = root.resolve(strict=True)
    before = shared.validate_candidate(root, expected)
    value = exact_object(
        load_json(path),
        {
            "schema",
            "module",
            "context",
            "checkoutRoot",
            "evidenceRoot",
            "before",
            "after",
            "sourceObjects",
            "commands",
            "serviceBoundary",
            "status",
            "claims",
            "error",
            "receiptSha256",
        },
        "learning qualification receipt",
    )
    unsigned = {key: item for key, item in value.items() if key != "receiptSha256"}
    if value["receiptSha256"] != digest(canonical(unsigned)):
        raise QualificationError("qualification receipt checksum mismatch")
    if (
        value["schema"],
        value["module"],
        value["context"],
        value["serviceBoundary"],
    ) != (SCHEMA, "learning.artifacts", expected, "in_process_owner_api"):
        raise QualificationError(
            "receipt belongs to another source, run, or service boundary"
        )
    actual_claims = exact_object(
        value["claims"], set(claims(True)), "qualification claims"
    )
    if any(actual_claims[key] is not item for key, item in claims(True).items()):
        raise QualificationError("qualification cannot self-certify external authority")
    if value["status"] != "passed" or value["error"] is not None:
        raise QualificationError("qualification did not finish successfully")
    if (
        value["before"] != before
        or value["after"] != before
        or value["sourceObjects"] != source_objects(root)
    ):
        raise QualificationError("receipt differs from the clean current candidate")
    checkout = Path(bounded_text(value["checkoutRoot"], "execution checkout", 4096))
    original_evidence = Path(
        bounded_text(value["evidenceRoot"], "execution evidence", 4096)
    )
    if (
        not checkout.is_absolute()
        or not original_evidence.is_absolute()
        or original_evidence.is_relative_to(checkout)
        or ".." in checkout.parts
        or ".." in original_evidence.parts
    ):
        raise QualificationError("execution locations are invalid or overlap")
    commands = value["commands"]
    plan = command_plan()
    if not isinstance(commands, list) or len(commands) != len(plan):
        raise QualificationError("all ten required tasks must have retained results")
    evidence = path.absolute().parent
    for index, (command, spec) in enumerate(zip(commands, plan, strict=True)):
        command = exact_object(
            command,
            {"name", "argv", "timeoutSeconds", "minimumTests", "exactTests", "record"},
            "task entry",
        )
        if (
            command["name"],
            command["argv"],
            command["timeoutSeconds"],
            command["minimumTests"],
            command["exactTests"],
        ) != (
            spec.name,
            list(spec.argv),
            spec.timeout_seconds,
            spec.minimum_tests,
            exact_tests(spec),
        ):
            raise QualificationError(
                "required task order, command, deadline or test count changed"
            )
        if (
            type(command["timeoutSeconds"]) is not int
            or type(command["minimumTests"]) is not int
        ):
            raise QualificationError("task bounds require exact integer types")
        if command["exactTests"] is not None and type(command["exactTests"]) is not int:
            raise QualificationError("exact regression count requires an integer")
        exact_object(command["record"], {"path", "bytes", "sha256"}, "task record")
        if command["record"]["path"] != f"{index:02}-{spec.name}.json":
            raise QualificationError("task result path was substituted")
        verify_task(evidence, command["record"], spec, expected, before, checkout)
    if shared.validate_candidate(root, expected) != before:
        raise QualificationError("source changed during evidence verification")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--source-tree", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-attempt", required=True)
    args = parser.parse_args()
    try:
        expected = context(
            args.source_sha, args.source_tree, args.run_id, args.run_attempt
        )
        if args.action == "run":
            return run(args.root, args.output, expected)
        verify_receipt(args.root, args.output, expected)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"learning.artifacts qualification rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
