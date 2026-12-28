#!/usr/bin/env python3
"""Execute the one frozen P01 command and retain its complete original evidence."""
import argparse
import json
import os
import platform
import re
import sys
import traceback
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ridge"))
from execution_support_v1 import actual_neuron_test_executable, checked_file, file_record
from execution_support_v1 import read_freeze, retain_fresh_junit, retain_prior_junit
from execution_support_v1 import run_owned, verify_leaf, write_bytes_new, write_json_new
from run_controls_v1 import environment
from originals_v1 import TEST, collect_logs, inventory, verify_originals


def accepted_command(command):
    return (command["exit_code"] == 0 and not command["timed_out"]
            and command["terminal_confirmed"] and command["terminal_receipt_saved"]
            and not command["infrastructure_errors"])


def verify_first_attempt(directory, cases, frames):
    if len(cases) != 1 or cases[0]["name"] != TEST or cases[0]["failed"] or cases[0]["skipped"]:
        raise ValueError("one exact passing P01 JUnit testcase required")
    binding = json.loads((directory / "JUNIT_BINDING.json").read_text())["current"]
    xml = ET.fromstring(checked_file(directory / "junit.xml", binding))
    xml_cases = xml.findall(".//testcase")
    if len(xml_cases) != 1:
        raise ValueError("unexpected original JUnit testcase count")
    tags = [node.tag for node in xml_cases[0].iter() if node is not xml_cases[0]]
    if any(tag not in {"system-out", "system-err", "properties", "property"} for tag in tags):
        raise ValueError("retry/failure/skipped/unrecognized original JUnit node")
    passed = []
    refused = []
    other_passes = []
    for row in frames["statuses"]:
        text = row["raw_line_utf8"]
        match = re.fullmatch(r"\s*(?P<status>[A-Z][A-Z0-9 /()+-]*)\s+\[[^\]\r\n]+\]\s+"
                             r"(?:\(\d+/\d+\)\s+)?\S+\s+(?P<name>\S+)\s*\n", text)
        if match is None:
            continue
        status = match.group("status").strip()
        if match.group("name") == TEST:
            (passed if status == "PASS" else refused).append(row)
        elif status == "PASS":
            other_passes.append(row)
    result = {"test":TEST, "plain_pass_lines":passed, "nonpass_lines":refused,
              "unexpected_other_pass_lines":other_passes, "junit_tags":tags,
              "explicit_prospective_retries":0, "unobserved_internal_work_is_zero":False}
    write_json_new(directory / "FIRST_ATTEMPT.json", result)
    if not passed or refused or other_passes:
        raise ValueError("original first-attempt status not established")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence_root.is_absolute():
        raise ValueError("absolute owned evidence root required")
    freeze = read_freeze(args.freeze, args.freeze_sha256)
    work = Path(freeze["worktree"])
    leaf = args.evidence_root / "leaf-v1"
    target = args.evidence_root / "target-v1"
    if target.exists() or any((args.evidence_root / p).exists() for p in
                             ("gate-v1", "post-test-v1", "fix-v1", "fmt-v1")):
        raise ValueError("fresh target and sole invocation required")
    verify_leaf(freeze, leaf)
    directory = args.evidence_root / "gate-v1"
    directory.mkdir()
    result = {"schema":"hepta.memory.prequential.gate.v1", "accepted":False,
        "source_commit":freeze["worktree_head"], "source_freeze_sha256":args.freeze_sha256,
        "new_production_permissions":False, "production_owner_adoptions":0,
        "automatic_extra_invocations":0, "exact_test":TEST, "scoped_command_attempts":0,
        "toolchain_commands":[], "unobserved_model_calls":"unknown"}
    command = prior = frames = cases = executable = original_inventory = None
    errors = []
    def retain_error(phase, error):
        item = {"phase":phase, "type":type(error).__name__, "message":str(error),
                "traceback":"".join(traceback.format_exception(error))}
        errors.append(item)
        print(json.dumps({"prequential_collection_error":item}), file=sys.stderr, flush=True)
    try:
        env = environment(target)
        env["HEPTA_PREQUENTIAL_EVIDENCE_ROOT"] = str(directory / "originals")
        argv = ["just", "--justfile", str(work / "justfile"), "test", "--manifest-path",
            str(leaf / "codex-rs/Cargo.toml"), "--locked", "--offline", "--release", "--lib",
            "-p", "codex-hepta-neuron", "-E", "test(=" + TEST + ")",
            "--success-output", "immediate", "--failure-output", "immediate",
            "--no-output-indent", "--status-level", "all", "--final-status-level", "all",
            "--test-threads", "1", "--retries", "0"]
        identities = [["rustc","--version","--verbose"], ["cargo","--version"],
                      ["cargo","nextest","--version"], ["just","--version"]]
        if argv != freeze["gate_argv"] or identities != freeze["toolchain_argv"]:
            raise ValueError("frozen invocation changed")
        write_json_new(directory / "START.json", {"argv":argv, "environment":env,
            "toolchain_commands":identities, "platform":platform.platform(), "python":sys.version,
            "cpu_count":os.cpu_count(), "load_average":os.getloadavg(),
            "junit_store":str(leaf / "codex-rs/target"), "test_threads":1, "retries":0,
            "cost_scope":"whole owned just build/test, including locks, build, fixture, I/O and failure; toolchain identity commands separately retained",
            "no_speed_hypothesis":True})
        prior = retain_prior_junit(leaf / "codex-rs/target", directory, require_absent=True)
        for index, identity_command in enumerate(identities):
            receipt = run_owned(identity_command, leaf / "codex-rs", env,
                                directory / f"toolchain-{index:02}", 30)
            result["toolchain_commands"].append(receipt)
            if not accepted_command(receipt):
                raise ValueError("toolchain identity command failed; no test launch")
        result["scoped_command_attempts"] = 1
        command = run_owned(argv, work, env, directory / "command", 1200)
        result["command"] = command
    except BaseException as error:
        retain_error("owned_invocation", error)
    if command is not None:
        try:
            executable = actual_neuron_test_executable(target)
            data = checked_file(executable["path"], executable)
            write_bytes_new(directory / "tested-neuron-binary", data)
            result["original_executable"] = executable
            result["retained_executable"] = file_record(directory / "tested-neuron-binary")
        except BaseException as error:
            retain_error("retain_actual_binary", error)
        try:
            frames = collect_logs(directory, command)
            result["completed_frames"] = len(frames["completed"])
            result["aborted_frames"] = len(frames["aborted"])
            result["io_error_frames"] = len(frames["io_errors"])
        except BaseException as error:
            retain_error("original_log_collection", error)
        try:
            cases = retain_fresh_junit(leaf / "codex-rs/target", directory,
                                      command["started_unix_ns"], prior)
            result["junit_cases"] = cases
        except BaseException as error:
            retain_error("original_junit", error)
    try:
        original_inventory = inventory(directory)
        result["original_inventory"] = file_record(directory / "ORIGINAL_JOURNAL_INVENTORY.json")
    except BaseException as error:
        retain_error("original_artifact_inventory", error)
    try:
        if errors or command is None or not accepted_command(command):
            raise ValueError("command or original retention failed; no replay")
        if frames["aborted"] or frames["io_errors"] or frames["malformed_markers"]:
            raise ValueError("original run contains abort/I/O/unknown marker evidence")
        if len(frames["completed"]) != 1:
            raise ValueError("one complete original P01 frame required")
        verify_first_attempt(directory, cases, frames)
        control = verify_originals(directory, original_inventory, frames["completed"][0]["value"], executable)
        result["actual_control_readback"] = file_record(directory / "ORIGINAL_CONTROL_READBACK.json")
        result["actual_prelabel_predictions"] = control["actual_prelabel_predictions"]
        result["trace_scope_complete"] = True
        result["unobserved_model_calls"] = "outside the retained same-thread trace scope, not inferred"
        result["accepted"] = True
    except BaseException as error:
        retain_error("complete_control_validation", error)
    try:
        verify_leaf(freeze, leaf)
        read_freeze(args.freeze, args.freeze_sha256)
        result["source_and_leaf_unchanged"] = True
    except BaseException as error:
        retain_error("final_source_verification", error)
        result["source_and_leaf_unchanged"] = False
        result["accepted"] = False
    result["collection_errors"] = errors
    result["accepted"] = result["accepted"] and not errors
    try:
        write_json_new(directory / "FINISH.json", result)
    except BaseException as error:
        retain_error("final_receipt_publication", error)
        raise
    print(json.dumps({"accepted":result["accepted"], "scoped_command_attempts":result["scoped_command_attempts"],
                      "actual_prelabel_predictions":result.get("actual_prelabel_predictions"),
                      "collection_errors":errors}, sort_keys=True))
    if not result["accepted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
