#!/usr/bin/env python3
"""Fixed Agentd repair qualification: four Rust targets, exactly 27 named cases.

Reuse the original execution/nextest/profile/limits and reviewed 715 runner.
The independently reviewed first-attempt SLOW parser is copied unchanged.
Only this explicit scope is qualified; old failures and full defaults remain.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
from fractions import Fraction
import re
import shutil
import subprocess
import sys
import time

import hepta_cell_ubuntu_qualification as full
import hepta_ci_exec as execution

REPOSITORY = full.REPOSITORY
BRANCH = "refs/heads/research/hepta-external-agentd-qualification-20261230-b949"
PRODUCTION_BASE = "6b2307479b6213e1b64a1da1e2cd11a25d4557c6"
PRODUCTION_TREE = "67ef4ff363e7fc6d44c7c8434d7dc64567819ee0"
FORMAT_BASE = "cd2e213602ab13db218fd2ca5eb43e29c934fc1c"
REQUEST = (
    "research/decentralized_cell_continual_20261229_b949/"
    "integration/external_mcp_observation_20261230/EXTERNAL_AGENTD_QUALIFICATION_REQUEST.json"
)
ADDED_PATHS = frozenset((
    ".github/workflows/hepta-external-agentd-ubuntu-qualification.yml",
    "scripts/hepta_external_agentd_ubuntu_qualification.py",
    "scripts/test_hepta_external_agentd_ubuntu_qualification.py",
    REQUEST,
    "research/decentralized_cell_continual_20261229_b949/"
    "integration/external_mcp_observation_20261230/EXTERNAL_AGENTD_QUALIFICATION_SCOPE_ZH.md",
))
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
    "codex-rs/.config/nextest.toml": "b4d157a15341bce7a32d6a1eb7003787d3ede138",
    "codex-rs/rust-toolchain.toml": "917d2492264a35bc9c0feaef41878d8825870866",
    "codex-rs/hepta-agentd/src/external_mcp_public.rs": "a02afd4c43a7dc05eb519d684e13a74c42118948",
    "codex-rs/hepta-agentd/src/external_mcp_capture.rs": "76099c2a5e981b850c915afc18bb81713c3317da",
    ".github/workflows/hepta-external-successor-ubuntu-qualification.yml": "4cfc50e3169afd621b2c40973ddc6090bc629336",
    "scripts/hepta_external_successor_ubuntu_qualification.py": "006f854ae2b152794eea9436f57d2690252149b8"
}
TEST_CASES = {
    "03-external-owner": {
        "binary": "codex-hepta-agentd::external_mcp_cell",
        "tests": [
            "actual_external_mcp_trains_one_row_through_separate_q24_and_dual_cell_owners",
            "actual_external_zero_calls_refuse_a_training_observation",
            "actual_external_multiple_calls_refuse_subset_selection",
            "actual_external_failed_call_refuses_a_successful_label"
        ]
    },
    "04-native-regression": {
        "binary": "codex-hepta-agentd::native_q24_encoder",
        "tests": [
            "owner_tests::actual_payloads_bind_the_complete_current_bundle_and_head",
            "owner_tests::incomplete_shapes_roles_and_changed_numeric_payloads_do_not_alias",
            "owner_tests::swapped_actual_payloads_and_unselected_claims_are_rejected",
            "owner_tests::replaced_disk_tensor_never_replaces_the_pinned_numbers",
            "owner_tests::either_selection_expiry_closes_both_loaded_components",
            "owner_tests::every_retained_component_rejects_expiry_after_real_current_readback",
            "owner_tests::either_selector_rotation_requires_actual_new_trust_and_cold_load",
            "owner_tests::either_weight_or_head_dataset_withdrawal_closes_the_loaded_pair",
            "owner_tests::every_full_component_manifest_is_required_again_at_current_use",
            "owner_tests::an_actual_new_head_needs_new_current_selection_binding_and_generation",
            "physical_tests::actual_selected_tensors_execute_for_original_native_request_under_real_owners",
            "adoption_tests::published_head_adopts_same_owners_and_next_original_request_consumes_new_generation",
            "adoption_tests::adopted_native_use_rechecks_training_source_and_actual_withdrawal_owner",
            "adoption_tests::adopted_native_use_rechecks_next_source_and_actual_withdrawal_owner",
            "mcp_training_tests::model_only_single_mcp_proposal_rejects_without_entering_selected_encoder",
            "mcp_training_tests::model_only_zero_mcp_proposals_reject_without_entering_selected_encoder",
            "mcp_training_tests::model_only_multiple_mcp_proposals_reject_without_entering_selected_encoder",
            "mcp_training_tests::model_only_failed_service_arguments_reject_before_any_tool_or_encoder"
        ]
    },
    "05-external-adoption": {
        "binary": "codex-hepta-agentd::external_mcp_cell_adoption",
        "tests": [
            "actual_external_adoption_changes_second_original_request_and_preserves_history",
            "actual_external_adopted_use_refuses_training_source_revocation",
            "actual_external_adopted_use_refuses_next_source_revocation",
            "actual_external_next_source_for_other_scope_cannot_use_adopted_head"
        ]
    },
    "06-native-model-only": {
        "binary": "codex-hepta-agentd::native_public_mcp_projection",
        "tests": [
            "actual_model_only_native_capture_replays_empty_mcp_and_refuses_cancelled_use"
        ]
    }
}
CLI_STAGES = frozenset(("03-external-owner", "04-native-regression",
                        "05-external-adoption", "06-native-model-only"))


PRIOR_PARSER_EVIDENCE = {
    "source": "715eeac661dd2f7ecabdb610117ea41c7b3f591c",
    "run_id": 52906582492,
    "attempt": 1,
    "evidence_commit": "50468ca52df88861fd010bb0abc007dd6d8883b8",
    "receipt_blob": "1d73a6edd66e0fdb4361b67a4acd81137aa61c91",
    "log_sha256": "6bab9e8153bd3ba40c11fa578dd376f3ecb2d847f031775a58ee5146d2dfb2f4",
    "actual_passed": 4,
    "scope": "historical-original-source-only"
}


def plan(binary):
    return [
        ("02-same-source-cli-build", [
            "cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
        ], 0),
        ("03-external-owner", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "external_mcp_cell", "--test-threads=1",
        ], 4),
        ("04-native-regression", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "native_q24_encoder", "--test-threads=1",
        ], 18),
        ("05-external-adoption", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "external_mcp_cell_adoption", "--test-threads=1",
        ], 4),
        ("06-native-model-only", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "native_public_mcp_projection", "--test-threads=1",
        ], 1),
    ]


def require_context(environment, system):
    if (system != "linux" or environment.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or environment.get("RUNNER_OS") != "Linux"
            or environment.get("GITHUB_REPOSITORY") != REPOSITORY
            or environment.get("GITHUB_REF") != BRANCH
            or environment.get("GITHUB_EVENT_NAME") != "push"):
        raise ValueError("only the explicit component-branch hosted Linux push is admitted")
    source = environment.get("GITHUB_SHA", "")
    if (re.fullmatch(r"[0-9a-f]{40}", source) is None
            or environment.get("SOURCE_SHA") != source
            or environment.get("TESTED_SHA") != source
            or environment.get("HEPTA_CI_LANE") != "source-head"):
        raise ValueError("component source-head identity mismatch")
    return source


def validate_scope(root, frozen):
    if frozen["parents"] != [PRODUCTION_BASE]:
        raise ValueError("component source must directly extend the fixed production source")
    if execution.git("rev-parse", f"{PRODUCTION_BASE}^{{tree}}") != PRODUCTION_TREE:
        raise ValueError("fixed production tree differs")
    raw = subprocess.check_output([
        "git", "diff", "--name-status", "--no-renames", "-z",
        PRODUCTION_BASE, frozen["commit"],
    ], cwd=root).split(b"\0")
    rows = list(zip(raw[0::2], raw[1::2]))
    if (len(rows) != len(ADDED_PATHS) or any(status != b"A" for status, _ in rows)
            or {os.fsdecode(path) for _, path in rows} != ADDED_PATHS):
        raise ValueError("component source contains changes outside the five reviewed CI files")
    for path, expected in PRESERVED_BLOBS.items():
        content = (root / path).read_bytes()
        observed = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        if observed != expected or execution.git("rev-parse", f"HEAD:{path}") != expected:
            raise ValueError(f"original workflow, runner or defaults changed: {path}")


def named_cases(output, record, binary, expected):
    """Admit exact runner lines bound to this command's retained raw log.

    First-attempt SLOW progress is not a retry. Its exact case, ordering,
    increasing positive thresholds and Summary count must agree. Failed,
    retried or flaky results remain in the raw log and are never admitted.
    """
    try:
        name = record["log_file"]
        if not isinstance(name, str) or re.fullmatch(r"[0-9a-z-]+\.json\.[0-9a-f]{32}\.log", name) is None:
            raise ValueError("unrecognized invocation-owned log name")
        with (output / name).open("rb") as stream:
            raw = stream.read(64 * 1024 * 1024 + 1)
        if (len(raw) > 64 * 1024 * 1024 or type(record.get("log_bytes")) is not int
                or len(raw) != record["log_bytes"]
                or hashlib.sha256(raw).hexdigest() != record.get("log_sha256")):
            raise ValueError("raw log differs from the execution receipt")
        lines = re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8")).splitlines()
        runs = [i for i, line in enumerate(lines) if re.match(r"\s*Nextest run ID\b", line)]
        starts = [i for i, line in enumerate(lines) if re.match(r"\s*Starting\b", line)]
        summaries = [i for i, line in enumerate(lines) if re.match(r"\s*Summary\b", line)]
        if len(runs) != 1 or len(starts) != 1 or len(summaries) != 1 or not runs[0] < starts[0] < summaries[0]:
            raise ValueError("one complete fixed-count local nextest run is required")
        if (re.fullmatch(r"\s*Nextest run ID [0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12} with nextest profile: local", lines[runs[0]]) is None
                or re.fullmatch(rf"\s*Starting {len(expected)} tests across 1 binary(?: \(\d+ tests? skipped\))?", lines[starts[0]]) is None):
            raise ValueError("local profile, count or single binary differs")
        seconds = r"\d+(?:\.\d+)?"
        duration = rf"\[\s*{seconds}s\]"
        summary = re.fullmatch(
            rf"\s*Summary {duration} {len(expected)} tests run: {len(expected)} passed"
            r"(?: \(([1-9]\d*) slow\))?, \d+ skipped",
            lines[summaries[0]],
        )
        if summary is None:
            raise ValueError("component summary contains failures, retries or different counts")
        slow_count = int(summary[1]) if summary[1] else 0
        if slow_count > len(expected):
            raise ValueError("slow count exceeds the actual passing case count")
        matched = []
        slow_thresholds = {}
        slow_progress_events = 0
        for index, line in enumerate(lines):
            slow = re.fullmatch(rf"\s*TRY 1 SLOW \[>\s*({seconds})s\] (\S+) (\S+)", line)
            row = re.fullmatch(rf"\s*PASS \[\s*({seconds})s\] (\S+) (\S+)", line)
            if slow:
                elapsed = Fraction(slow[1])
                if (not starts[0] < index < summaries[0] or slow[2] != binary
                        or slow[3] not in expected or slow[3] in matched
                        or elapsed <= slow_thresholds.get(slow[3], Fraction(0))):
                    raise ValueError("first-attempt slow progress differs from its pending exact case")
                slow_thresholds[slow[3]] = elapsed
                slow_progress_events += 1
            elif row:
                if (not starts[0] < index < summaries[0] or row[2] != binary
                        or row[3] not in expected or row[3] in matched
                        or Fraction(row[1]) < slow_thresholds.get(row[3], Fraction(0))):
                    raise ValueError("PASS result differs from its exact original case or progress")
                matched.append(row[3])
            elif re.match(r"\s*(?:PASS|SLOW|FAIL|TRY|FLAKY|RETRY|TIMEOUT|EXECFAIL|LEAK|SKIP)\b", line):
                raise ValueError("non-success or unrecognized runner result retained")
        if slow_count != len(slow_thresholds):
            raise ValueError("Summary slow count differs from actual first-attempt slow cases")
        return {"passed": len(matched) == len(expected) and set(matched) == set(expected),
                "expected_binary": binary, "expected": list(expected), "observed": matched,
                "log_file": name, "log_bytes": len(raw), "log_sha256": record["log_sha256"],
                "run": lines[runs[0]], "summary": lines[summaries[0]],
                "slow_count": slow_count, "slow_progress_events": slow_progress_events,
                "slow_cases": sorted(slow_thresholds)}
    except (OSError, ValueError, KeyError, UnicodeError) as error:
        return {"passed": False, "reason": str(error)}


def initialize(output, environment):
    source = require_context(environment, sys.platform)
    root, output, binary = full.paths(output, environment)
    frozen = execution.identity()
    if frozen["dirty"] or frozen["commit"] != source or frozen["parents"] != [PRODUCTION_BASE]:
        raise ValueError("component checkout is not the clean event source with the fixed parent")
    value = {
        "schema": "hepta.external-agentd-repair-qualification.v1", "status": "initialized",
        "scope": "external-owner-4-complete-native-q24-18-external-adoption-4-native-model-only-1",
        "source": frozen, "production_base": PRODUCTION_BASE,
        "started_monotonic": time.monotonic(), "total_seconds": full.TOTAL_SECONDS,
        "locks": {name: full.file_identity(root / name)
                  for name in ("codex-rs/Cargo.lock", "MODULE.bazel.lock")},
        "request_blob": execution.git("rev-parse", f"HEAD:{REQUEST}"),
        "request_content_is_not_executed": True, "format_base": FORMAT_BASE,
        "run_id": environment.get("GITHUB_RUN_ID"),
        "run_attempt": environment.get("GITHUB_RUN_ATTEMPT"), "job": environment.get("GITHUB_JOB"),
        "binary": str(binary), "default_full_qualification_executed": False,
        "previous_mcp_failures_reclassified": False,
        "prior_parser_evidence": PRIOR_PARSER_EVIDENCE,
        "prior_parser_reexecuted": False, "new_source_parser_tests_claimed": 0,
        "stages": [{"name": name, "command": command, "minimum_tests": minimum}
                   for name, command, minimum in plan(binary)],
    }
    full.write_json(output / "SOURCE.json", value, exclusive=True)


def run(output, environment):
    require_context(environment, sys.platform)
    root, output, binary = full.paths(output, environment)
    state = full.read_json(output / "SOURCE.json")
    if state["source"] != execution.identity():
        raise ValueError("component checkout changed after initialization")
    validate_scope(root, state["source"])
    full.write_json(output / "SCOPE.json", {
        "production_source_unchanged": True, "preserved_blobs": PRESERVED_BLOBS,
        "new_ci_paths": sorted(ADDED_PATHS), "format_base": FORMAT_BASE,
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
    stages = plan(binary)
    admitted = {}
    retained_binary = None
    for stage in stages:
        name, command, minimum = stage
        seconds = full.remaining_seconds(state["started_monotonic"], time.monotonic())
        reason = "qualification_budget_exhausted" if seconds <= 0 else None
        if reason is None and name in CLI_STAGES:
            if not admitted.get("02-same-source-cli-build") or retained_binary is None:
                reason = "same_source_cli_build_not_admitted"
            elif full.observed_binary(binary) != retained_binary:
                reason = "same_source_cli_changed_before_use"
        if reason:
            full.blocked(output, stage, reason)
            admitted[name] = False
            continue
        print(json.dumps({"stage": name, "command": command, "remaining_seconds": seconds}), flush=True)
        if minimum:
            junit.unlink(missing_ok=True)
        execution.run(output / f"{name}.json", command,
                      minimum_tests=minimum, timeout_seconds=seconds)
        record = full.read_json(output / f"{name}.json")
        admitted[name] = full.passed(record, stage, state["source"])
        if minimum:
            expected = TEST_CASES[name]["tests"]
            test_binary = TEST_CASES[name]["binary"]
            cases = named_cases(output, record, test_binary, expected)
            full.write_json(output / f"{name}.cases.json", cases, exclusive=True)
            if junit.is_file():
                shutil.copyfile(junit, output / f"{name}.junit.xml")
            admitted[name] = (admitted[name] and cases["passed"]
                              and record.get("observed_passed_tests") == len(expected))
        elif admitted[name]:
            retained_binary = full.observed_binary(binary)
            admitted[name] = "error" not in retained_binary
            full.write_json(output / "CLI_BINARY.json", {
                "status": "admitted" if admitted[name] else "failed",
                "source": state["source"], "binary": retained_binary,
                "cargo_lock": state["locks"]["codex-rs/Cargo.lock"],
            }, exclusive=True)
        if name in CLI_STAGES:
            observed = full.observed_binary(binary)
            unchanged = observed == retained_binary
            full.write_json(output / f"CLI_AFTER_{name}.json", {
                "unchanged": unchanged, "binary": observed,
            }, exclusive=True)
            admitted[name] = admitted[name] and unchanged
        if record.get("status") == "interrupted":
            break
    post = {}
    if full.may_postprocess(stages, admitted):
        post["fix"] = full.postprocess(output, "07-fix", [
            "just", "fix", "--locked", "-p", "codex-hepta-neuron",
            "-p", "codex-hepta-agentd", "-p", "codex-hepta-infer-worker-host",
            "-p", "codex-app-server-client",
        ], state)
        post["fmt"] = full.postprocess(output, "08-fmt", [
            "just", "fmt", "--base", FORMAT_BASE,
        ], state)
    else:
        full.write_json(output / "POSTPROCESS_NOT_STARTED.json", {
            "status": "not_started", "reason": "all_named_components_and_build_must_pass",
        }, exclusive=True)
    full.write_json(output / "ADMISSIONS.json", {
        "component_stages": admitted,
        "postprocess": {name: record["status"] for name, record in post.items()},
        "no_tests_after_fix_or_fmt": True, "default_full_qualification_executed": False,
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
        records[stage["name"]] = full.read_json(path) if path.exists() else {
            "status": "not_started", "reason": "no_dispatch_record",
        }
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
        "schema": "hepta.external-agentd-repair-qualification.v1",
        "status": "passed" if passed else "failed_or_incomplete",
        "scope": state["scope"], "tested_source": state["source"],
        "production_base": PRODUCTION_BASE, "after_head_identity": after,
        "locks_before": state["locks"], "locks_after": locks,
        "stages": records, "admissions": admissions,
        "derivative_identity": {"base_commit": state["source"]["commit"],
            "base_tree": state["source"]["tree"], "patch": full.file_identity(output / "POSTPROCESS.patch"),
            "changed_files": changed, "untracked_files": untracked},
        "postprocess_changes_retested": False, "no_automatic_git_commit_or_push": True,
        "default_full_qualification_executed": False, "previous_mcp_failures_reclassified": False,
        "prior_parser_evidence": PRIOR_PARSER_EVIDENCE,
        "prior_parser_reexecuted": False, "new_source_parser_tests_claimed": 0,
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
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"component qualification {args.mode} failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
