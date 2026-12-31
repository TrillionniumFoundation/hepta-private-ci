#!/usr/bin/env python3
"""Exact-source qualification of two named components, never the full Cell gate."""

import argparse
from fractions import Fraction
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
import hepta_ci_exec as execution

REPOSITORY = full.REPOSITORY
BRANCH = "refs/heads/research/hepta-components-qualification-r2-20261230-b949"
PRODUCTION_BASE = "42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c"
PRODUCTION_TREE = "cdd4b4b570538296417f6cc82fe117e329deca03"
FORMAT_BASE = "cd2e213602ab13db218fd2ca5eb43e29c934fc1c"
REQUEST = (
    "research/decentralized_cell_continual_20261229_b949/"
    "integration_20261230/COMPONENT_QUALIFICATION_REQUEST.json"
)
ADDED_PATHS = frozenset((
    ".github/workflows/hepta-cell-components-ubuntu-qualification.yml",
    "scripts/hepta_cell_components_ubuntu_qualification.py",
    "scripts/test_hepta_cell_components_ubuntu_qualification.py",
    REQUEST,
    "research/decentralized_cell_continual_20261229_b949/"
    "integration_20261230/COMPONENT_QUALIFICATION_SCOPE_ZH.md",
))
PRESERVED_BLOBS = {
    ".github/workflows/hepta-cell-continual-ubuntu-qualification.yml":
        "43b7603d343ed950afc475d18a4b8b490411e127",
    "scripts/hepta_cell_ubuntu_qualification.py":
        "b381dec2c2dc57ca1ba8085709172495ee9673dd",
    "scripts/hepta_ci_exec.py": "c9434b3a4afb31f80e323d543936386a2fa738de",
    "scripts/run-nextest.py": "1ed63abe84267b320cbfb0123a70aac5507f4595",
    "scripts/format.py": "4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb",
    "justfile": "a215a76cf407ace9715bca39c20497014e7dd4dc",
}
CLIENT_TESTS = (
    "observed_turn_start::tests::actual_request_matches_complete_params_and_oversize_is_never_dispatched",
    "observed_turn_start::tests::actual_server_rejection_retains_request_provenance_without_success",
    "observed_turn_start::tests::full_serialization_accepts_exact_byte_limit_and_rejects_utf8_overflow",
    "observed_turn_start::tests::malformed_actual_response_cannot_construct_observed_exchange",
)
ADOPTION_TESTS = (
    "adoption_tests::published_head_adopts_same_owners_and_next_original_request_consumes_new_generation",
    "adoption_tests::adopted_native_use_rechecks_training_source_and_actual_withdrawal_owner",
    "adoption_tests::adopted_native_use_rechecks_next_source_and_actual_withdrawal_owner",
)


def plan(binary):
    return [
        ("01-observed-turn-client", [
            "just", "test", "--locked", "-p", "codex-app-server-client",
            "--lib", "observed_turn_start::tests::", "--test-threads=1",
        ], len(CLIENT_TESTS)),
        ("02-same-source-cli-build", [
            "cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
        ], 0),
        ("03-adoption-next-request", [
            "env", f"HEPTA_COGNITIVE_TEST_CODEX_EXE={binary}",
            "just", "test", "--locked", "-p", "codex-hepta-agentd",
            "--test", "native_q24_encoder", "adoption_tests::", "--test-threads=1",
        ], len(ADOPTION_TESTS)),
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
        count_noun = "test" if len(expected) == 1 else "tests"
        if (re.fullmatch(r"\s*Nextest run ID [0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12} with nextest profile: local", lines[runs[0]]) is None
                or re.fullmatch(rf"\s*Starting {len(expected)} {count_noun} across 1 binary(?: \(\d+ tests? skipped\))?", lines[starts[0]]) is None):
            raise ValueError("local profile, count or single binary differs")
        seconds = r"\d+(?:\.\d+)?"
        duration = rf"\[\s*{seconds}s\]"
        summary = re.fullmatch(
            rf"\s*Summary {duration} {len(expected)} {count_noun} run: {len(expected)} passed"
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
        "schema": "hepta.cell-component-qualification.v1", "status": "initialized",
        "scope": "observed-turn-client-4-and-adoption-3",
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
        if name == "03-adoption-next-request":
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
            expected = CLIENT_TESTS if name == "01-observed-turn-client" else ADOPTION_TESTS
            test_binary = ("codex-app-server-client" if name == "01-observed-turn-client"
                           else "codex-hepta-agentd::native_q24_encoder")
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
        if name == "03-adoption-next-request":
            observed = full.observed_binary(binary)
            unchanged = observed == retained_binary
            full.write_json(output / "CLI_AFTER_ADOPTION.json", {
                "unchanged": unchanged, "binary": observed,
            }, exclusive=True)
            admitted[name] = admitted[name] and unchanged
        if record.get("status") == "interrupted":
            break
    post = {}
    if full.may_postprocess(stages, admitted):
        post["fix"] = full.postprocess(output, "04-fix", [
            "just", "fix", "--locked", "-p", "codex-app-server-client", "-p", "codex-hepta-agentd",
        ], state)
        post["fmt"] = full.postprocess(output, "05-fmt", [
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
        "schema": "hepta.cell-component-qualification.v1",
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
