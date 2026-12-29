#!/usr/bin/env python3
"""One frozen scoped neuron gate with original per-attempt feature-expansion traces."""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
import sys
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ridge"))
from execution_support_v1 import actual_neuron_test_executable, checked_file, file_record
from execution_support_v1 import read_freeze, retain_fresh_junit, retain_prior_junit
from execution_support_v1 import run_owned, verify_leaf, write_bytes_new, write_json_new
from run_controls_v1 import environment, required_controls as original_required_controls

MARKER = b"HEPTA_MEMORY_FEATURE_EXPANSION_CONTROL_V1 "
ABORTED = b"HEPTA_MEMORY_RIDGE_ABORTED_V1 "

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate original JSON key")
        result[key] = value
    return result

def invalid_constant(value):
    raise ValueError("nonfinite original JSON constant: " + value)

def parse_frame(raw, prefix):
    if not raw.startswith(prefix) or not raw.endswith(b"\n"):
        raise ValueError("original trace must have exact zero-indent LF framing")
    text = raw[len(prefix):-1].decode("utf-8")
    value, end = json.JSONDecoder(object_pairs_hook=unique, parse_constant=invalid_constant).raw_decode(text)
    if end != len(text) or type(value) is not dict:
        raise ValueError("original trace has trailing content or wrong shape")
    return value

def collect_originals(directory, command, expected):
    completed, aborted, statuses = [], [], []
    for stream in ("stdout", "stderr"):
        raw = checked_file(directory / "command" / (stream + ".log"), command[stream])
        offset = 0
        for line_number, line in enumerate(raw.splitlines(keepends=True), 1):
            identity = {"stream": stream, "line_number": line_number, "byte_offset": offset,
                        "byte_length": len(line), "raw_sha256": hashlib.sha256(line).hexdigest()}
            for prefix, destination in ((MARKER, completed), (ABORTED, aborted)):
                if prefix in line:
                    value = parse_frame(line, prefix)
                    destination.append({**identity, "raw_line_utf8": line.decode("utf-8"), "value": value})
            if (any(word in line for word in (b"Summary", b"SKIP", b"TRY ", b"FLAKY", b"FAIL"))
                    or any(row["test"].encode() in line for row in expected.values())):
                statuses.append({**identity, "raw_line_utf8": line.decode("utf-8")})
            offset += len(line)
    write_json_new(directory / "COMPLETE_ORIGINAL_TRACES.json", completed)
    write_json_new(directory / "ABORTED_ORIGINAL_TRACES.json", aborted)
    write_json_new(directory / "NEXTEST_STATUS_LINES.json", statuses)
    return completed, aborted

def first_attempt_evidence(directory, expected):
    """Require actual JUnit and nextest evidence, even if a failed scope emitted nothing."""
    binding = json.loads((directory / "JUNIT_BINDING.json").read_bytes())["current"]
    raw = checked_file(directory / "junit.xml", binding)
    xml_cases = ET.fromstring(raw).findall(".//testcase")
    status_lines = json.loads((directory / "NEXTEST_STATUS_LINES.json").read_bytes())
    controls, issues = {}, []
    for control, registered in expected.items():
        name = registered["test"]
        cases = [case for case in xml_cases if case.attrib.get("name") == name]
        item = {"test": name, "junit_matches": len(cases), "junit_child_tags": [],
                "original_status_lines": [], "plain_pass_status_lines": 0, "issues": []}
        if len(cases) != 1:
            item["issues"].append("missing_or_duplicate_original_junit_testcase")
        else:
            tags = [node.tag for node in cases[0].iter() if node is not cases[0]]
            item["junit_child_tags"] = tags
            # Retry/error/skip nodes and any unrecognized nested representation refuse.
            if any(tag not in {"system-out", "system-err", "properties", "property"} for tag in tags):
                item["issues"].append("retry_failure_skip_or_unrecognized_original_junit_node")
        pattern = (r"\s*(?P<status>[A-Z][A-Z0-9 /()+-]*)\s+\[[^\]\r\n]+\]\s+"
                   r"(?:\(\d+/\d+\)\s+)?\S+\s+"
                   + re.escape(name) + r"\s*\n")
        for observation in status_lines:
            line = observation["raw_line_utf8"]
            if name not in line:
                continue
            match = re.fullmatch(pattern, line)
            bad_prefix = line.lstrip().startswith(
                ("TRY ", "FLAKY", "FAIL ", "TIMEOUT", "ABORT ", "EXECFAIL", "SKIP ", "LEAK"))
            if match is not None or bad_prefix:
                item["original_status_lines"].append(observation)
            if match is not None and match.group("status").strip() == "PASS":
                item["plain_pass_status_lines"] += 1
            elif match is not None or bad_prefix:
                item["issues"].append("original_status_is_not_a_plain_first_pass")
        if item["plain_pass_status_lines"] == 0:
            item["issues"].append("plain_original_nextest_pass_status_unobserved")
        item["first_attempt_confirmed"] = not item["issues"]
        controls[control] = item
        if item["issues"]:
            issues.append(control)
    result = {"schema": "hepta.memory-feature-expansion.first-attempt.v1",
              "original_junit": binding, "controls": controls, "accepted": not issues,
              "refused_or_unknown_controls": issues,
              "unobserved_internal_calls": "unknown" if issues else None,
              "stock_retry_policy_unchanged": True,
              "missing_trace_is_not_evidence_of_zero_calls": True,
              "original_complete_command_cost_must_be_retained": True}
    write_json_new(directory / "FIRST_ATTEMPT_EVIDENCE.json", result)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence_root.is_absolute():
        raise ValueError("absolute evidence root required")
    freeze = read_freeze(args.freeze, args.freeze_sha256)
    work = Path(freeze["worktree"])
    leaf, target = args.evidence_root / "leaf-v1", args.evidence_root / "target-v1"
    if any((args.evidence_root / name).exists() for name in ("fix-v1", "fmt-v1")):
        raise ValueError("no extra gate after post-test style work")
    verify_leaf(freeze, leaf)
    protocol_path = work / freeze["feature_protocol"]["path"]
    protocol = json.loads(checked_file(protocol_path, freeze["feature_protocol"]))
    expected = {row["id"]: row for row in protocol["controls"]}
    if sorted(expected) != [f"F{i:02}" for i in range(1, 13)]:
        raise ValueError("fixed twelve-control roster differs")
    required = original_required_controls(leaf) + [row["test"] for row in protocol["controls"]]
    if len(required) != 52 or len(set(required)) != 52:
        raise ValueError("original40 plus new12 exact names required")
    directory = args.evidence_root / "gate-v1"
    directory.mkdir(exist_ok=False)
    result = {"schema": "hepta.memory-feature-expansion.gate.v1", "accepted": False,
              "source_freeze_sha256": args.freeze_sha256, "source_commit": freeze["worktree_head"],
              "new_authority": False, "automatic_supplementary_trials": False}
    command, prior, failure = None, None, None
    try:
        env = environment(target)
        argv = ["just", "--justfile", str(work / "justfile"), "test", "--manifest-path",
                str(leaf / "codex-rs/Cargo.toml"), "--locked", "--offline", "--release",
                "--lib", "-p", "codex-hepta-neuron", "--success-output", "immediate",
                "--failure-output", "immediate", "--no-output-indent", "--status-level", "all",
                "--final-status-level", "all"]
        if argv != freeze["gate_argv"]:
            raise ValueError("exact gate command differs from frozen registration")
        write_json_new(directory / "START.json", {"argv": argv, "environment": env,
            "required_controls": required, "stock_retries_retained": True,
            "expected_first_attempt_totals": protocol["expected_first_attempt_totals"],
            "scope": "whole original command includes build and all scoped regressions",
            "junit_store": str(leaf / "codex-rs/target")})
        prior = retain_prior_junit(leaf / "codex-rs/target", directory, require_absent=True)
        command = run_owned(argv, work, env, directory / "command", 1200)
        result["command"] = command
        # Collect original trace bytes before JUnit may reject a compile-only failure.
        completed, aborted = collect_originals(directory, command, expected)
        result["complete_control_ids"] = [row["value"].get("control") for row in completed]
        result["aborted_new_controls"] = [row for row in aborted if row["value"].get("control") in expected]
        cases = retain_fresh_junit(leaf / "codex-rs/target", directory, command["started_unix_ns"], prior)
        result["junit_cases"] = len(cases)
        result["junit_passed"] = sum(not row["failed"] and not row["skipped"] for row in cases)
        result["junit_failed"] = [row for row in cases if row["failed"]]
        result["junit_skipped_entries"] = [row for row in cases if row["skipped"]]
        passed = {row["name"] for row in cases if not row["failed"] and not row["skipped"]}
        result["missing_required_controls"] = sorted(set(required) - passed)
        result["first_attempt_evidence"] = first_attempt_evidence(directory, expected)
        if not result["first_attempt_evidence"]["accepted"]:
            raise ValueError("actual original JUnit/status evidence does not establish twelve first-attempt passes")
        if sorted(result["complete_control_ids"]) != sorted(expected) or result["aborted_new_controls"]:
            raise ValueError("finite first-attempt qualification has missing, repeated or aborted new controls")
        actual_totals = {name: 0 for name in protocol["trace_classes"]}
        for observation in completed:
            value = observation["value"]
            control, trace = value["control"], value["trace"]
            if trace["control"] != control or trace["counts"] != expected[control]["expected_calls"]:
                raise ValueError("actual nested call trace differs: " + control)
            for name, counts in trace["counts"].items():
                if any(type(v) is not int or v < 0 for v in counts.values()):
                    raise ValueError("invalid actual count type")
                if counts["entered"] != counts["completed"] + counts["refused_or_unwound"]:
                    raise ValueError("unclosed actual call entry")
                actual_totals[name] += counts["entered"]
        if actual_totals != protocol["expected_first_attempt_totals"]:
            raise ValueError("actual completed first-attempt totals differ")
        result["actual_new_control_nested_calls"] = actual_totals
        result["nested_classes_must_not_be_summed_as_model_calls"] = True
        if (command["exit_code"] != 0 or command["timed_out"] or not command["terminal_confirmed"]
                or not command["terminal_receipt_saved"] or command["infrastructure_errors"]
                or result["junit_failed"] or result["missing_required_controls"]):
            raise ValueError("actual complete scoped command failed")
        executable = actual_neuron_test_executable(target)
        data = checked_file(executable["path"], executable)
        write_bytes_new(directory / "tested-neuron-binary", data)
        result["original_executable"] = executable
        result["retained_executable"] = file_record(directory / "tested-neuron-binary")
        result["accepted"] = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "traceback": "".join(traceback.format_exception(error))}
        write_bytes_new(directory / "EXCEPTION.txt", failure["traceback"].encode())
        print(failure["traceback"], file=sys.stderr, flush=True)
    finally:
        result["failure"] = failure
        result["command"] = command
        try:
            read_freeze(args.freeze, args.freeze_sha256)
            verify_leaf(freeze, leaf)
            result["all_frozen_worktree_and_leaf_bytes_unchanged"] = True
        except BaseException as error:
            result["accepted"] = False
            result["all_frozen_worktree_and_leaf_bytes_unchanged"] = False
            result["source_after_error"] = "".join(traceback.format_exception(error))
        write_json_new(directory / "FINISH.json", result)
    print(json.dumps({"accepted": result["accepted"], "junit_passed": result.get("junit_passed"),
                     "new_control_counts": result.get("actual_new_control_nested_calls"),
                     "failure": failure, "finish": str(directory / "FINISH.json")}, sort_keys=True))
    return 0 if result["accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
