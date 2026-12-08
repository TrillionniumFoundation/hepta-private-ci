#!/usr/bin/env python3
"""Execute and reverify the complete, exact-source runtime.codex CI plan.

These records qualify a repository candidate only. The current CI execution
owner brackets every actual command; its complete logs accompany this receipt.
A local checksum is integrity metadata, not a signature or release authority.
"""

import argparse
from dataclasses import dataclass
import hashlib
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __package__:
    from . import hepta_ci_exec as execution
    from . import hepta_ci_runtime_binaries as runtime
    from .runtime_codex_evidence import (
        EvidenceError,
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        hex_digest,
        integer,
        inventory_entry,
        json_bytes,
        load_json,
        read_beneath,
        verify_entry,
    )
else:
    import hepta_ci_exec as execution
    import hepta_ci_runtime_binaries as runtime
    from runtime_codex_evidence import (
        EvidenceError,
        MAX_JSON_BYTES,
        bounded_text,
        canonical,
        digest,
        exact_object,
        hex_digest,
        integer,
        inventory_entry,
        json_bytes,
        load_json,
        read_beneath,
        verify_entry,
    )

SCHEMA = "hepta.runtime-codex.qualification.v2"
QualificationError = EvidenceError
PACKAGES = (
    "codex-hepta-codex-adapter",
    "codex-hepta-infer-core",
    "codex-hepta-agent-protocol",
    "codex-hepta-agentd",
    "codex-hepta-infer-worker-host",
)
PACKAGE_ARGS = tuple(arg for name in PACKAGES for arg in ("-p", name))
SOURCE_PATHS = (
    "codex-rs/hepta-codex-adapter/src/lib.rs",
    "codex-rs/hepta-infer-core/src/native_control.rs",
    "codex-rs/hepta-infer-worker-host/src/native_app_server.rs",
    "codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs",
    "codex-rs/hepta-agentd/src/lane_b_runtime.rs",
    "codex-rs/hepta-agentd/tests/runtime_codex_product_e2e.rs",
    "docs/modules/runtime.codex/TECHNICAL.md",
    "docs/modules/runtime.codex/FAULT_MATRIX.md",
    "docs/modules/runtime.codex/IMPLEMENTATION_MAP.json",
)
FALSE_CLAIMS = (
    "targetHostQualified",
    "realProviderQualified",
    "independentAcceptance",
    "activation",
    "promotion",
    "release",
)


@dataclass(frozen=True)
class CommandSpec:
    name: str
    argv: tuple[str, ...]
    timeout_seconds: int
    minimum_tests: int = 0


def command_plan(evidence: Path) -> tuple[CommandSpec, ...]:
    """Keep every original obligation, using the current just/nextest owner."""
    return (
        CommandSpec("format", ("just", "fmt-check"), 600),
        CommandSpec(
            "compile",
            ("cargo", "check", "--locked", *PACKAGE_ARGS, "--all-targets"),
            3600,
        ),
        CommandSpec(
            "runtime-binaries",
            (
                "python3",
                "../scripts/runtime_codex_qualification.py",
                "prepare-runtime",
                "--output",
                str(evidence / "runtime-binaries.json"),
            ),
            3600,
        ),
        CommandSpec(
            "adapter-tests", ("just", "test", "--locked", "-p", PACKAGES[0]), 1800, 1
        ),
        CommandSpec(
            "durable-control-tests",
            ("just", "test", "--locked", "-p", PACKAGES[1]),
            1800,
            1,
        ),
        CommandSpec(
            "agentd-state-tests",
            (
                "just",
                "test",
                "--locked",
                "-p",
                PACKAGES[3],
                "-E",
                "test(lane_b_runtime)",
                "--test-threads=1",
            ),
            1800,
            1,
        ),
        CommandSpec(
            "worker-boundary-tests",
            (
                "just",
                "test",
                "--locked",
                "-p",
                PACKAGES[4],
                "--test-threads=1",
            ),
            2400,
            1,
        ),
        CommandSpec(
            "product-e2e",
            (
                "just",
                "test",
                "--locked",
                "-p",
                PACKAGES[3],
                "--test",
                "runtime_codex_product_e2e",
                "-E",
                "test(=runtime_codex_product_caller_commits_one_authorized_terminal_turn)",
                "--test-threads=1",
            ),
            2400,
            1,
        ),
        CommandSpec(
            "strict-clippy",
            (
                "cargo",
                "clippy",
                "--locked",
                *PACKAGE_ARGS,
                "--all-targets",
                "--",
                "-D",
                "warnings",
            ),
            3600,
        ),
    )


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        text=True,
    ).strip()


def identity(root: Path) -> dict:
    if git(root, "rev-parse", "--show-toplevel") != str(root):
        raise QualificationError("checkout root differs from the requested source")
    # Neither an index flag nor sparse checkout may hide source modifications.
    flags = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), "ls-files", "-v", "-z"],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    ).split(b"\0")
    if any(entry and (entry[:1].islower() or entry[:1] == b"S") for entry in flags):
        raise QualificationError(
            "source contains assume-unchanged or skip-worktree entries"
        )
    metadata = git(root, "cat-file", "-p", "HEAD").split("\n\n", 1)[0].splitlines()
    return {
        "commit": git(root, "rev-parse", "HEAD"),
        "tree": git(root, "rev-parse", "HEAD^{tree}"),
        "parents": [line[7:] for line in metadata if line.startswith("parent ")],
        "dirty": bool(git(root, "status", "--porcelain", "--untracked-files=normal")),
    }


def required_skips(event: str, base: str) -> list[str]:
    if event == "push" and base == "0" * 40:
        return ["synthetic-merge"]
    if event not in {"push", "pull_request"}:
        raise QualificationError(
            "qualification requires an explicit push or pull-request source"
        )
    hex_digest(base, "required comparison base", 40)
    return []


def expected_context(
    mode: str,
    source_sha: str,
    source_tree: str,
    base_sha: str | None,
    candidate_sha: str,
    candidate_tree: str,
    run_id: str,
    run_attempt: str,
) -> dict:
    if mode not in ("exact-head", "synthetic-merge"):
        raise QualificationError("an explicit qualification lane is required")
    for value in (source_sha, source_tree, candidate_sha, candidate_tree):
        hex_digest(value, "candidate identity", 40)
    if mode == "synthetic-merge":
        hex_digest(base_sha, "base identity", 40)
    elif base_sha is not None or (candidate_sha, candidate_tree) != (
        source_sha,
        source_tree,
    ):
        raise QualificationError(
            "exact-head must be the admitted source commit and tree"
        )
    if any(
        not isinstance(value, str) or re.fullmatch(r"[1-9][0-9]*", value) is None
        for value in (run_id, run_attempt)
    ):
        raise QualificationError("a complete workflow run and attempt are required")
    return {
        "mode": mode,
        "sourceSha": source_sha,
        "sourceTree": source_tree,
        "baseSha": base_sha,
        "candidateSha": candidate_sha,
        "candidateTree": candidate_tree,
        "runId": run_id,
        "runAttempt": run_attempt,
    }


def validate_candidate(root: Path, context: dict) -> dict:
    overrides = {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_SHALLOW_FILE",
        "GIT_NAMESPACE",
        "GIT_REPLACE_REF_BASE",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_SYSTEM",
        "GIT_CONFIG_GLOBAL",
    }
    if overrides.intersection(os.environ):
        raise QualificationError(
            "Git repository/index/config overrides are not qualification inputs"
        )
    actual = identity(root)
    if actual["dirty"] or (actual["commit"], actual["tree"]) != (
        context["candidateSha"],
        context["candidateTree"],
    ):
        raise QualificationError(
            "qualification candidate is dirty or has another exact identity"
        )
    if (
        git(root, "rev-parse", context["sourceSha"] + "^{tree}")
        != context["sourceTree"]
    ):
        raise QualificationError("source tree differs from its exact commit")
    if context["mode"] == "synthetic-merge":
        if actual["parents"] != [context["baseSha"], context["sourceSha"]]:
            raise QualificationError(
                "candidate has different ordered base/source parents"
            )
        merged = git(
            root, "merge-tree", "--write-tree", context["baseSha"], context["sourceSha"]
        )
        if merged != actual["tree"]:
            raise QualificationError("candidate differs from the recomputed merge tree")
    return actual


def source_objects(root: Path) -> list[dict]:
    result = []
    for relative in SOURCE_PATHS:
        data = read_beneath(root, relative)
        blob = hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest()
        if git(root, "rev-parse", f"HEAD:{relative}") != blob:
            raise QualificationError(
                "selected source bytes differ from the committed blob"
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
    return {
        "repositoryCandidateQualified": passed,
        **dict.fromkeys(FALSE_CLAIMS, False),
    }


def write_receipt(output: Path, value: dict) -> None:
    value.pop("receiptSha256", None)
    value["receiptSha256"] = digest(canonical(value))
    with tempfile.NamedTemporaryFile("wb", dir=output.parent, delete=False) as stream:
        pending = Path(stream.name)
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    try:
        pending.replace(output)
    finally:
        pending.unlink(missing_ok=True)


def run(root: Path, output: Path, context: dict) -> int:
    root = root.resolve(strict=True)
    if not output.is_absolute() or output.resolve().is_relative_to(root):
        raise QualificationError(
            "qualification evidence must be outside the source checkout"
        )
    before = validate_candidate(root, context)
    sources = source_objects(root)
    output.parent.mkdir(parents=True, exist_ok=False)
    receipt = {
        "schema": SCHEMA,
        "module": "runtime.codex",
        "context": context,
        "checkoutRoot": str(root),
        "evidenceRoot": str(output.parent),
        "before": before,
        "after": None,
        "sourceObjects": sources,
        "commands": [],
        "runtime": None,
        "status": "running",
        "claims": claims(False),
        "error": None,
    }
    write_receipt(output, receipt)
    environment = {
        **os.environ,
        "SOURCE_SHA": context["sourceSha"],
        "TESTED_SHA": context["candidateSha"],
        "BASE_SHA": context["baseSha"] or "",
        "HEPTA_CI_LANE": "source-head"
        if context["mode"] == "exact-head"
        else "base-merge",
        "GITHUB_RUN_ID": context["runId"],
        "GITHUB_RUN_ATTEMPT": context["runAttempt"],
        "GITHUB_JOB": context["mode"],
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    artifacts = []
    try:
        for index, spec in enumerate(command_plan(output.parent)):
            if validate_candidate(root, context) != before:
                raise QualificationError("source changed between required commands")
            child_environment = runtime.test_environment(
                artifacts, PACKAGES, environment
            )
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
            result = subprocess.run(
                command, cwd=root / "codex-rs", env=child_environment, check=False
            )
            receipt["commands"].append(
                {
                    "name": spec.name,
                    "argv": list(spec.argv),
                    "timeoutSeconds": spec.timeout_seconds,
                    "minimumTests": spec.minimum_tests,
                    "record": inventory_entry(
                        output.parent, record.name, MAX_JSON_BYTES
                    ),
                }
            )
            write_receipt(output, receipt)
            if result.returncode:
                raise QualificationError(f"required command failed: {spec.name}")
            if spec.name == "runtime-binaries":
                runtime_path = output.parent / "runtime-binaries.json"
                receipt["runtime"] = inventory_entry(
                    output.parent, runtime_path.name, MAX_JSON_BYTES
                )
                artifacts = load_json(runtime_path)["artifacts"]
        runtime.test_environment(artifacts, PACKAGES, environment)
        receipt["after"] = validate_candidate(root, context)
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
        receipt["after"] = identity(root)
    finally:
        write_receipt(output, receipt)
    if receipt["status"] != "passed":
        return 1
    try:
        verify_receipt(root, output, context)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt["status"] = "failed"
        receipt["claims"] = claims(False)
        receipt["error"] = str(error)
        write_receipt(output, receipt)
        return 1
    return 0


def prepare_runtime(root: Path, output: Path) -> None:
    if not output.is_absolute() or output.resolve().is_relative_to(root.resolve()):
        raise QualificationError("runtime build evidence must be outside source")
    plan = runtime.binary_plan(PACKAGES)
    artifacts = runtime.build_binaries(root / "codex-rs", plan, output)
    records = [
        inventory_entry(
            output.parent, f"{output.name}.runtime-build-{index}", MAX_JSON_BYTES
        )
        for index in range(len(plan))
    ]
    value = {"packages": list(PACKAGES), "artifacts": artifacts, "records": records}
    with output.open("xb") as stream:
        stream.write(canonical(value) + b"\n")


def verify_record(
    evidence: Path,
    entry: dict,
    spec: CommandSpec,
    context: dict,
    before: dict,
    checkout: Path,
) -> None:
    record = json_bytes(verify_entry(evidence, entry, MAX_JSON_BYTES))
    if not isinstance(record, dict):
        raise QualificationError("execution record must be an object")
    expected = {
        "schema_version": 1,
        "source_sha": context["sourceSha"],
        "tested_sha": context["candidateSha"],
        "base_sha": context["baseSha"] or "",
        "lane": "source-head" if context["mode"] == "exact-head" else "base-merge",
        "command": list(spec.argv),
        "working_directory": str(checkout / "codex-rs"),
        "run_id": context["runId"],
        "run_attempt": context["runAttempt"],
        "job": context["mode"],
        "status": "passed",
        "before": before,
        "after": before,
    }
    if any(record.get(name) != value for name, value in expected.items()) or record.get(
        "error"
    ):
        raise QualificationError(
            "execution record differs from its required command, run or source"
        )
    integer(record.get("schema_version"), "execution schema", minimum=1, maximum=1)
    if (
        record["before"].get("dirty") is not False
        or record["after"].get("dirty") is not False
    ):
        raise QualificationError(
            "execution record lacks an explicit clean source identity"
        )
    for name in (
        "command_exit_code",
        "exit_code",
        "returncode",
        "observed_failed_tests",
    ):
        integer(record.get(name), name, minimum=0, maximum=0)
    for name in ("timed_out", "output_limit_exceeded"):
        if record.get(name) is not False:
            raise QualificationError(
                "execution record was incomplete or exceeded its bounds"
            )
    integer(
        record.get("minimum_tests"),
        "minimum test count",
        minimum=spec.minimum_tests,
        maximum=spec.minimum_tests,
    )
    if (
        type(record.get("timeout_seconds")) not in (int, float)
        or record["timeout_seconds"] != spec.timeout_seconds
    ):
        raise QualificationError("command deadline differs from the required plan")
    elapsed = record.get("elapsed_seconds")
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise QualificationError("command duration is missing or non-finite")
    filename = record.get("log_file")
    if (
        not isinstance(filename, str)
        or re.fullmatch(re.escape(entry["path"]) + r"\.[0-9a-f]{32}\.log", filename)
        is None
    ):
        raise QualificationError("execution log does not belong to its retained record")
    log = verify_entry(
        evidence,
        {
            "path": filename,
            "bytes": record.get("log_bytes"),
            "sha256": record.get("log_sha256"),
        },
    )
    passed, failed = execution.observed_test_counts(
        log.decode("utf-8", errors="replace")
    )
    integer(record.get("observed_passed_tests"), "observed tests", minimum=0)
    if (
        failed
        or passed < spec.minimum_tests
        or record.get("observed_passed_tests") != passed
    ):
        raise QualificationError(
            "retained log does not prove the required nonempty tests"
        )
    if (
        context["mode"] == "synthetic-merge"
        and record.get("recomputed_merge_tree") != context["candidateTree"]
    ):
        raise QualificationError(
            "execution record lacks the exact recomputed merge tree"
        )


def verify_runtime(
    evidence: Path, entry: dict, context: dict, before: dict, checkout: Path
) -> None:
    value = exact_object(
        json_bytes(verify_entry(evidence, entry, MAX_JSON_BYTES)),
        {"packages", "artifacts", "records"},
        "runtime build",
    )
    if value["packages"] != list(PACKAGES):
        raise QualificationError("runtime binaries were prepared for different owners")
    plan = runtime.binary_plan(PACKAGES)
    commands = runtime.build_commands(plan)
    if not isinstance(value["records"], list) or len(value["records"]) != len(commands):
        raise QualificationError("runtime build records are incomplete")
    for index, (record, command) in enumerate(
        zip(value["records"], commands, strict=True)
    ):
        if record.get("path") != f"runtime-binaries.json.runtime-build-{index}":
            raise QualificationError("unexpected runtime build record")
        verify_record(
            evidence,
            record,
            CommandSpec("runtime-build", tuple(command), 3600),
            context,
            before,
            checkout,
        )
    artifacts = value["artifacts"]
    if not isinstance(artifacts, list) or len(artifacts) != 1:
        raise QualificationError("the genuine codex runtime binary is required")
    artifact = exact_object(
        artifacts[0],
        {
            "package",
            "package_id",
            "target",
            "source_path",
            "path",
            "target_directory",
            "sha256",
        },
        "runtime artifact",
    )
    if (
        artifact["package"] != "codex-cli"
        or artifact["target"] != "codex"
        or artifact["source_path"] != str(checkout / "codex-rs/cli/src/main.rs")
    ):
        raise QualificationError("runtime artifact belongs to another native target")
    bounded_text(artifact["package_id"], "runtime package ID", 2048)
    target = Path(
        bounded_text(artifact["target_directory"], "runtime target directory", 4096)
    )
    path = Path(bounded_text(artifact["path"], "runtime executable", 4096))
    if (
        not target.is_absolute()
        or not path.is_relative_to(target)
        or ".." in path.parts
    ):
        raise QualificationError(
            "runtime executable is outside the recorded Cargo target"
        )
    hex_digest(artifact["sha256"], "runtime binary digest")


def verify_receipt(root: Path, path: Path, context: dict) -> None:
    root = root.resolve(strict=True)
    before = validate_candidate(root, context)
    receipt = exact_object(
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
            "runtime",
            "status",
            "claims",
            "error",
            "receiptSha256",
        },
        "qualification receipt",
    )
    unsigned = {
        name: value for name, value in receipt.items() if name != "receiptSha256"
    }
    if receipt["receiptSha256"] != digest(canonical(unsigned)):
        raise QualificationError("qualification receipt checksum changed")
    if (
        receipt["schema"] != SCHEMA
        or receipt["module"] != "runtime.codex"
        or receipt["context"] != context
    ):
        raise QualificationError(
            "receipt belongs to another exact candidate or workflow run"
        )
    claim_values = exact_object(
        receipt["claims"], set(claims(True)), "repository claims"
    )
    if any(
        claim_values[name] is not expected for name, expected in claims(True).items()
    ):
        raise QualificationError("repository claims require exact booleans")
    if receipt["status"] != "passed" or receipt["error"] is not None:
        raise QualificationError(
            "receipt does not prove the closed repository-only claim"
        )
    if (
        receipt["before"] != before
        or receipt["after"] != before
        or receipt["sourceObjects"] != source_objects(root)
    ):
        raise QualificationError(
            "receipt source differs from the clean current candidate"
        )
    checkout = Path(bounded_text(receipt["checkoutRoot"], "execution checkout", 4096))
    original_evidence = Path(
        bounded_text(receipt["evidenceRoot"], "execution evidence", 4096)
    )
    if (
        not checkout.is_absolute()
        or not original_evidence.is_absolute()
        or original_evidence.is_relative_to(checkout)
        or ".." in checkout.parts
        or ".." in original_evidence.parts
    ):
        raise QualificationError("execution locations are unsafe or overlap")
    plan = command_plan(original_evidence)
    commands = receipt["commands"]
    if not isinstance(commands, list) or len(commands) != len(plan):
        raise QualificationError("required qualification command set is incomplete")
    evidence = path.absolute().parent
    for index, (command, spec) in enumerate(zip(commands, plan, strict=True)):
        command = exact_object(
            command,
            {"name", "argv", "timeoutSeconds", "minimumTests", "record"},
            "command entry",
        )
        if (
            command["name"],
            command["argv"],
            command["timeoutSeconds"],
            command["minimumTests"],
        ) != (spec.name, list(spec.argv), spec.timeout_seconds, spec.minimum_tests):
            raise QualificationError("required command order, argv or bounds differ")
        integer(
            command["timeoutSeconds"],
            "required deadline",
            minimum=spec.timeout_seconds,
            maximum=spec.timeout_seconds,
        )
        integer(
            command["minimumTests"],
            "required tests",
            minimum=spec.minimum_tests,
            maximum=spec.minimum_tests,
        )
        exact_object(command["record"], {"path", "bytes", "sha256"}, "command record")
        if command["record"].get("path") != f"{index:02}-{spec.name}.json":
            raise QualificationError("required command record was substituted")
        verify_record(evidence, command["record"], spec, context, before, checkout)
    exact_object(receipt["runtime"], {"path", "bytes", "sha256"}, "runtime record")
    if receipt["runtime"].get("path") != "runtime-binaries.json":
        raise QualificationError("runtime binary evidence is missing")
    verify_runtime(evidence, receipt["runtime"], context, before, checkout)
    if validate_candidate(root, context) != before:
        raise QualificationError("source changed while evidence was verified")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "verify"):
        command = subparsers.add_parser(action)
        command.add_argument(
            "--root", type=Path, default=Path(__file__).resolve().parent.parent
        )
        command.add_argument("--output", type=Path, required=True)
        command.add_argument(
            "--mode", choices=("exact-head", "synthetic-merge"), required=True
        )
        command.add_argument("--source-sha", required=True)
        command.add_argument("--source-tree", required=True)
        command.add_argument("--base-sha")
        command.add_argument("--candidate-sha", required=True)
        command.add_argument("--candidate-tree", required=True)
        command.add_argument("--run-id", required=True)
        command.add_argument("--run-attempt", required=True)
    runtime_command = subparsers.add_parser("prepare-runtime")
    runtime_command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "prepare-runtime":
            prepare_runtime(Path(__file__).resolve().parent.parent, args.output)
            return 0
        context = expected_context(
            args.mode,
            args.source_sha,
            args.source_tree,
            args.base_sha,
            args.candidate_sha,
            args.candidate_tree,
            args.run_id,
            args.run_attempt,
        )
        if args.action == "run":
            return run(args.root, args.output, context)
        verify_receipt(args.root, args.output, context)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"runtime.codex qualification rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
