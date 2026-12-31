#!/usr/bin/env python3
"""Exact bundle-only journal qualification; one target and thirteen named cases.

Use the original execution logger, local nextest profile and reviewed named-case
parser. This never claims a two-owner adoption or a power-loss qualification.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import hepta_cell_ubuntu_qualification as full
import hepta_cell_components_ubuntu_qualification as components
import hepta_ci_exec as execution

REPOSITORY = full.REPOSITORY
BRANCH = "refs/heads/research/cell-bundle-journal-qualification-r2-20261230-b949"
PRODUCTION_BASE = "04c4b740a34e294cb0353386d0b2427889efffdc"
PRODUCTION_TREE = "60dd0fdfe99d8a3223d09b41683c5c86cba22dcf"
FORMAT_BASE = "1c8fd07d2ebb044cb909b44277afbf24723068c4"
SCHEMA = "hepta.cell-bundle-journal-qualification.v1"
SCOPE = "bundle-owner-file-witness-canonical-replay-13"
REQUEST = "research/decentralized_cell_continual_20261229_b949/integration/cell_bundle_journal_20261230/JOURNAL_QUALIFICATION_REQUEST.json"
ADDED_PATHS = frozenset([
    ".github/workflows/hepta-cell-bundle-journal-ubuntu-qualification.yml",
    "scripts/hepta_cell_bundle_journal_ubuntu_qualification.py",
    "scripts/test_hepta_cell_bundle_journal_ubuntu_qualification.py",
    "research/decentralized_cell_continual_20261229_b949/integration/cell_bundle_journal_20261230/JOURNAL_QUALIFICATION_REQUEST.json",
    "research/decentralized_cell_continual_20261229_b949/integration/cell_bundle_journal_20261230/JOURNAL_QUALIFICATION_SCOPE_ZH.md"
])
PRESERVED_BLOBS = {
    ".github/workflows/hepta-cell-continual-ubuntu-qualification.yml": "43b7603d343ed950afc475d18a4b8b490411e127",
    "scripts/hepta_cell_ubuntu_qualification.py": "b381dec2c2dc57ca1ba8085709172495ee9673dd",
    "scripts/hepta_ci_exec.py": "c9434b3a4afb31f80e323d543936386a2fa738de",
    "scripts/run-nextest.py": "1ed63abe84267b320cbfb0123a70aac5507f4595",
    "scripts/format.py": "4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
    "justfile": "a215a76cf407ace9715bca39c20497014e7dd4dc",
    "scripts/hepta_cell_components_ubuntu_qualification.py": "65518d2981d4ed267d1f068904eec2d21ebe8523",
    "codex-rs/Cargo.lock": "4f6811961617b3aae4add73e3d1ac53d844937e7",
    "MODULE.bazel.lock": "f936f3864e540dd8e6b80fe80274bfd77b31a08a",
    "codex-rs/hepta-learning-artifacts/Cargo.toml": "24ef35d8a42adab0a9d4e8adaca4c2422468c8d7",
    "codex-rs/hepta-types/Cargo.toml": "753e54835f933be4bf647417b2fb4c90a5e55181",
    "codex-rs/rust-toolchain.toml": "917d2492264a35bc9c0feaef41878d8825870866",
    "codex-rs/.config/nextest.toml": "b4d157a15341bce7a32d6a1eb7003787d3ede138",
    "scripts/hepta_ci_history.py": "aac7ae88296c7d32e2ea0a837714b3f5dc2d3fe8",
    "scripts/just-shell.py": "bb2db6ebc4312a301ee39d2793fde16289d046d8",
    "codex-rs/Cargo.toml": "7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8",
    "codex-rs/hepta-learning-artifacts/src/storage.rs": "f26d45bb2b9e0ec39cc84be3bac029b9684a67b8",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs": "3d1386a8eeacd7580a955bf365c3e01b5df90792",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs": "4a2363d5f3e28ae59952dddb9c7d9d07e11ec8d1",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal.rs": "db687495710992730efb8475ae8965111cdb5e9b",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_types.rs": "4088a934938039cda66bf2b7d06f8f086fc13a85",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_codec.rs": "92886543cad4b50faff5559aff8cc0f83540148c",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_witness.rs": "6945cb499d499d4a3d3de8ef35fea59b215c6996",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_test_support.rs": "d7e28c1b53c76bfcd801f91268f55fb11ae0af27",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_codec_tests.rs": "0beec915e6a932d057d323d9ce5bfbdab9b56896",
    "codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_journal_tests.rs": "a7290e2f050aba970ebd5628a0c70f6b27440170",
    "codex-rs/hepta-learning-artifacts/src/lib.rs": "a09cccd3be826029f8a5767ebe66c0a3ec266c88"
}
TEST_BINARY = "codex-hepta-learning-artifacts"
TEST_NAMES = [
    "cell_parameter_bundle_journal_codec::tests::canonical_records_preserve_full_requests_and_distinct_operation_ids",
    "cell_parameter_bundle_journal_codec::tests::malformed_version_length_tail_and_truncations_are_rejected",
    "cell_parameter_bundle_journal_codec::tests::receipt_and_original_cas_identity_must_match_before_storage",
    "cell_parameter_bundle_journal_codec::tests::rollback_full_body_and_historical_receipts_remain_distinct",
    "cell_parameter_bundle_journal::tests::original_file_cold_open_replays_full_requests_and_historical_ack",
    "cell_parameter_bundle_journal::tests::invalid_requests_and_capacity_leave_both_durable_files_unchanged",
    "cell_parameter_bundle_journal::tests::original_journal_and_witness_files_exclude_second_writers",
    "cell_parameter_bundle_journal::tests::synced_frame_before_witness_failure_is_cold_recovered_once",
    "cell_parameter_bundle_journal::tests::lost_ack_after_actual_durable_witness_is_cold_recovered_once",
    "cell_parameter_bundle_journal::tests::incomplete_unwitnessed_tail_is_trimmed_only_after_original_ack_is_proved",
    "cell_parameter_bundle_journal::tests::missing_witnessed_history_is_rejected_without_repair",
    "cell_parameter_bundle_journal::tests::cold_replay_rejects_tampered_body_and_independently_rehashed_wrong_receipt",
    "cell_parameter_bundle_journal::tests::wrong_identity_empty_or_torn_witness_and_oversized_journal_are_refused"
]
named_cases = components.named_cases


def plan():
    return [
        ("01-bundle-journal", [
            "just", "test", "--locked", "-p", "codex-hepta-learning-artifacts",
            "--lib", "cell_parameter_bundle_journal", "--test-threads=1",
        ], 13),
    ]


def require_context(environment, system):
    if (system != "linux" or environment.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or environment.get("RUNNER_OS") != "Linux"
            or environment.get("GITHUB_REPOSITORY") != REPOSITORY
            or environment.get("GITHUB_REF") != BRANCH
            or environment.get("GITHUB_EVENT_NAME") != "push"):
        raise ValueError("only the explicit bundle-journal hosted Linux push is admitted")
    source = environment.get("GITHUB_SHA", "")
    if (re.fullmatch(r"[0-9a-f]{40}", source) is None
            or environment.get("SOURCE_SHA") != source
            or environment.get("TESTED_SHA") != source
            or environment.get("HEPTA_CI_LANE") != "source-head"
            or environment.get("HEPTA_FORMAT_BASE") != FORMAT_BASE
            or environment.get("BASE_SHA") != FORMAT_BASE):
        raise ValueError("bundle qualification source or formatter identity mismatch")
    return source


def validate_scope(root, frozen):
    if frozen["parents"] != [PRODUCTION_BASE]:
        raise ValueError("qualification source must directly extend the fixed journal source")
    if execution.git("rev-parse", f"{PRODUCTION_BASE}^{{tree}}") != PRODUCTION_TREE:
        raise ValueError("fixed journal production tree differs")
    raw = subprocess.check_output([
        "git", "diff", "--name-status", "--no-renames", "-z",
        PRODUCTION_BASE, frozen["commit"],
    ], cwd=root).split(b"\0")
    rows = list(zip(raw[0::2], raw[1::2]))
    if (len(rows) != len(ADDED_PATHS) or any(status != b"A" for status, _ in rows)
            or {os.fsdecode(path) for _, path in rows} != ADDED_PATHS):
        raise ValueError("source contains changes outside the five reviewed CI files")
    for path, expected in PRESERVED_BLOBS.items():
        content = (root / path).read_bytes()
        observed = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        if observed != expected or execution.git("rev-parse", f"HEAD:{path}") != expected:
            raise ValueError(f"pinned source, storage, lock or original test tool changed: {path}")


def initialize(output, environment):
    source = require_context(environment, sys.platform)
    root, output, _ = full.paths(output, environment)
    frozen = execution.identity()
    if frozen["dirty"] or frozen["commit"] != source or frozen["parents"] != [PRODUCTION_BASE]:
        raise ValueError("checkout is not the clean event source with the fixed journal parent")
    value = {
        "schema": SCHEMA, "status": "initialized", "scope": SCOPE,
        "source": frozen, "production_base": PRODUCTION_BASE,
        "started_monotonic": time.monotonic(), "total_seconds": full.TOTAL_SECONDS,
        "locks": {name: full.file_identity(root / name)
                  for name in ("codex-rs/Cargo.lock", "MODULE.bazel.lock")},
        "request_blob": execution.git("rev-parse", f"HEAD:{REQUEST}"),
        "request_content_is_not_executed": True, "format_base": FORMAT_BASE,
        "run_id": environment.get("GITHUB_RUN_ID"),
        "run_attempt": environment.get("GITHUB_RUN_ATTEMPT"), "job": environment.get("GITHUB_JOB"),
        "default_full_qualification_executed": False,
        "same_source_cli_required": False, "whole_adoption_recovery_qualified": False,
        "stages": [{"name": name, "command": command, "minimum_tests": minimum}
                   for name, command, minimum in plan()],
    }
    full.write_json(output / "SOURCE.json", value, exclusive=True)


def run(output, environment):
    require_context(environment, sys.platform)
    root, output, _ = full.paths(output, environment)
    state = full.read_json(output / "SOURCE.json")
    if state["source"] != execution.identity():
        raise ValueError("checkout changed after journal qualification initialization")
    validate_scope(root, state["source"])
    full.write_json(output / "SCOPE.json", {
        "production_source_unchanged": True, "preserved_blobs": PRESERVED_BLOBS,
        "new_ci_paths": sorted(ADDED_PATHS), "format_base": FORMAT_BASE,
        "whole_adoption_recovery_qualified": False,
    }, exclusive=True)
    os.chdir(root / "codex-rs")
    full.write_json(output / "TOOLS.json", {
        name: subprocess.check_output(command, text=True).strip()
        for name, command in (("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
                              ("just", ["just", "--version"]),
                              ("nextest", ["cargo", "nextest", "--version"]),
                              ("uv", ["uv", "--version"]))
    }, exclusive=True)
    junit = Path(environment["CARGO_TARGET_DIR"]) / "nextest" / "local" / "junit.xml"
    stages = plan()
    admitted = {}
    for stage in stages:
        name, command, minimum = stage
        seconds = full.remaining_seconds(state["started_monotonic"], time.monotonic())
        if seconds <= 0:
            full.blocked(output, stage, "qualification_budget_exhausted")
            admitted[name] = False
            continue
        print(json.dumps({"stage": name, "command": command, "remaining_seconds": seconds}), flush=True)
        junit.unlink(missing_ok=True)
        execution.run(output / f"{name}.json", command,
                      minimum_tests=minimum, timeout_seconds=seconds)
        record = full.read_json(output / f"{name}.json")
        cases = named_cases(output, record, TEST_BINARY, TEST_NAMES)
        full.write_json(output / f"{name}.cases.json", cases, exclusive=True)
        if junit.is_file():
            shutil.copyfile(junit, output / f"{name}.junit.xml")
        admitted[name] = (full.passed(record, stage, state["source"])
                          and cases["passed"]
                          and record.get("observed_passed_tests") == len(TEST_NAMES))
        if record.get("status") == "interrupted":
            break
    post = {}
    if full.may_postprocess(stages, admitted):
        post["fix"] = full.postprocess(output, "02-fix", [
            "just", "fix", "--locked", "-p", "codex-hepta-learning-artifacts",
        ], state)
        if post["fix"]["status"] == "passed":
            post["fmt"] = full.postprocess(output, "03-fmt", [
                "just", "fmt", "--base", FORMAT_BASE,
            ], state)
        else:
            post["fmt"] = full.blocked(output, ("03-fmt", [
                "just", "fmt", "--base", FORMAT_BASE,
            ], 0), "scoped_fix_did_not_pass")
    else:
        full.write_json(output / "POSTPROCESS_NOT_STARTED.json", {
            "status": "not_started", "reason": "all_thirteen_named_journal_cases_must_pass",
        }, exclusive=True)
    full.write_json(output / "ADMISSIONS.json", {
        "component_stages": admitted,
        "postprocess": {name: record["status"] for name, record in post.items()},
        "no_tests_after_fix_or_fmt": True, "default_full_qualification_executed": False,
        "whole_adoption_recovery_qualified": False,
    }, exclusive=True)
    return collect(output, environment, successful_run=True)


def collect(output, environment, successful_run=False):
    root, output, _ = full.paths(output, environment)
    summary = output / "SUMMARY.json"
    if summary.exists():
        return 0 if full.read_json(summary).get("status") == "passed" else 1
    if not (output / "SOURCE.json").exists():
        full.write_json(summary, {"status": "not_started", "reason": "no_source_record"})
        return 1
    state = full.read_json(output / "SOURCE.json")
    records = {}
    for stage in state["stages"]:
        path = output / f"{stage['name']}.json"
        try:
            records[stage["name"]] = full.read_json(path) if path.exists() else {
                "status": "not_started", "reason": "no_dispatch_record",
            }
        except (OSError, ValueError) as error:
            records[stage["name"]] = {"status": "unreadable", "error": str(error)}
    path = output / "ADMISSIONS.json"
    admissions = full.read_json(path) if path.exists() else {}
    after = execution.identity()
    locks = {name: full.file_identity(root / name) for name in state["locks"]}
    patch = subprocess.check_output(["git", "diff", "--binary", "--full-index", "HEAD"], cwd=root)
    (output / "POSTPROCESS.patch").write_bytes(patch)
    changed = {}
    for raw in subprocess.check_output(["git", "diff", "--name-only", "-z", "HEAD"], cwd=root).split(b"\0"):
        if raw:
            name = os.fsdecode(raw)
            changed[name] = full.file_identity(root / name) if (root / name).is_file() else {"exists": False}
    untracked = [os.fsdecode(raw) for raw in subprocess.check_output([
        "git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=root).split(b"\0") if raw]
    passed = (successful_run and not untracked and after["commit"] == state["source"]["commit"]
              and locks == state["locks"]
              and all(admissions.get("component_stages", {}).get(stage["name"]) is True
                      for stage in state["stages"])
              and admissions.get("postprocess") == {"fix": "passed", "fmt": "passed"})
    result = {
        "schema": SCHEMA, "status": "passed" if passed else "failed_or_incomplete",
        "scope": state["scope"], "tested_source": state["source"],
        "production_base": PRODUCTION_BASE, "after_head_identity": after,
        "locks_before": state["locks"], "locks_after": locks,
        "stages": records, "admissions": admissions,
        "derivative_identity": {"base_commit": state["source"]["commit"],
            "base_tree": state["source"]["tree"], "patch": full.file_identity(output / "POSTPROCESS.patch"),
            "changed_files": changed, "untracked_files": untracked},
        "postprocess_changes_retested": False, "no_automatic_git_commit_or_push": True,
        "default_full_qualification_executed": False, "whole_adoption_recovery_qualified": False,
        "real_power_loss_experiment_performed": False,
        "independent_linux_result_not_a_mac_job_receipt": True,
        "setup_outcomes": environment.get("HEPTA_QUALIFICATION_SETUP_OUTCOMES", ""),
    }
    full.write_json(summary, result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("initialize", "run", "collect"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.mode == "initialize":
            initialize(args.output_dir, dict(os.environ))
            return 0
        if args.mode == "run":
            return run(args.output_dir, dict(os.environ))
        collect(args.output_dir, dict(os.environ))
        return 0  # Collection is not a passing qualification.
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"bundle journal qualification {args.mode} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
