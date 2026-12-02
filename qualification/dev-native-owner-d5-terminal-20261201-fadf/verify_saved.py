#!/usr/bin/env python3
"""Verify one fixed failed D5 artifact without executing its source or binaries."""

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile


COMMIT = "6d9b4a0b8befbb2a09d0377b0fc9744534a09125"
TREE = "1895e477c9ec08ec0771a3b204abb1bdc5175301"
PRODUCT = "74acb7ea4160a3d13d2a85880b61de6385626048"
FORMAT_BASE = "002ffead5afa110419d3e429c565112c8ceb5ab8"
ZIP_SHA = "901e8483f54a0c5d6e0f2da5e964afc6e6e895a556c7ff0186bcbb2e203e89a4"
GIT_INPUT_SHA = "d06e855db3e46f3531e006cfb49324ccc0044ec0799b87b92d0eef2341dc3745"
PREFIX = "dev-native-owner-worker-native-e5/"
QUALIFIER = "qualification/dev-native-owner-worker-native-e5-20261201-fadf/"
FAILED_PARENT = (
    "codex-hepta-agentd::dev_native_memory_owner",
    "dev_native_memory_real_owner_serializes_writes_and_revokes",
)
FAILURE_TEXT = "Error: agentd protocol error: agentd rejected request (request_rejected): invalid agentd configuration: context requires a 1..2048 byte query and a 1..4 result limit"
PACKAGES = [
    "codex-hepta-neuron", "codex-hepta-agentd", "codex-skills-extension", "codex-utils-pty",
    "codex-http-client", "codex-hepta-infer-worker-host", "codex-hepta-memory",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def decode(data):
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)


def identity(data):
    return {"bytes": len(data), "sha256": sha(data), "git_blob": git_blob(data)}


def verify(folder):
    raw = (folder / "ORIGINAL.zip").read_bytes()
    require(len(raw) == 2993591 and sha(raw) == ZIP_SHA, "fixed original ZIP")
    git_raw = (folder / "SOURCE_GIT_INPUT.json").read_bytes()
    require(sha(git_raw) == GIT_INPUT_SHA, "fixed derived Git expectations")
    git = decode(git_raw)
    require((git["commit"], git["tree"], git["complete_tree_entries"],
             git["complete_tree_truncated"]) == (COMMIT, TREE, 12777, False), "Git epoch")
    provenance = git["selection_provenance"]
    require(provenance["prior_paths_retained"] == 561 and
            provenance["updated_prior_paths"] == ["codex-rs/hepta-infer-worker-host/src/native_turn_remote_memory_tests.rs"] and
            len(provenance["new_qualifier_paths"]) == 7 and
            git["actual_full_git_api"]["url"].endswith("/" + TREE + "?recursive=1") and
            git["actual_full_git_api"]["response"]["sha256"] ==
            "f455bf5c9cde3f618823fee1fa0d0c0a11b388c8f3c85ea5bd00a181a6f5f96d",
            "actual complete Git tree and fixed selected-source provenance")
    with zipfile.ZipFile(folder / "ORIGINAL.zip") as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == len(set(names)) == 615, "unique exact ZIP member set")
        require(sum(entry.file_size for entry in infos) <= 64 * 1024 * 1024, "expanded bound")
        for entry in infos:
            path = PurePosixPath(entry.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in entry.filename
                    and path.as_posix() == entry.filename and not entry.flag_bits & 1,
                    "ordinary canonical archive path")
            require(not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16), "file member")
        files = {name[len(PREFIX):]: archive.read(name) for name in names if name.startswith(PREFIX)}
        outer_bytes = {name: archive.read(name) for name in names if not name.startswith(PREFIX)}
    require(set(outer_bytes) == {"dev-native-owner-tmp-controls.log", "dev-native-owner-report-controls.log"},
            "exact outside-prefix members")
    require(outer_bytes["dev-native-owner-tmp-controls.log"] == files["TEMP_CONTROLS.log"] and
            outer_bytes["dev-native-owner-report-controls.log"] == files["REPORT_CONTROLS.log"],
            "outside-prefix controls equal the retained originals")
    manifest = decode(files["MANIFEST.json"])
    require(len(manifest) == 612 and set(manifest) == set(files) - {"MANIFEST.json"}, "full manifest set")
    for name, expected in manifest.items():
        require({"bytes": len(files[name]), "sha256": sha(files[name])} == expected, "manifest: " + name)
    source = decode(files["SOURCE.json"])
    require((source["commit"], source["tree"], source["product_source"], source["format_base"]) ==
            (COMMIT, TREE, PRODUCT, FORMAT_BASE), "source epochs")
    source_files = {name[len("SOURCE_BEFORE/"):]: data for name, data in files.items()
                    if name.startswith("SOURCE_BEFORE/")}
    require(len(source_files) == 568 and set(source_files) == set(source["files"]) == set(git["files"]),
            "exact declared, retained and expected Git source sets")
    for path, data in source_files.items():
        expected = git["files"][path]
        require(sha(data) == source["files"][path] and git_blob(data) == expected["git_blob"] and
                len(data) == expected["bytes"] and expected["type"] == "blob", "source: " + path)
    inputs = decode(source_files[QUALIFIER + "INPUTS.json"])
    pins = decode(source_files[QUALIFIER + "SOURCE_PINS.json"])
    require(source["source_pins"] == pins and len(pins["files"]) == 91 and
            pins["product_source"] == inputs["product_source"] == PRODUCT and
            pins["format_base"] == inputs["format_base"] == FORMAT_BASE, "exact frozen pins")
    for path, expected in pins["files"].items():
        require(identity(source_files[path]) == expected, "frozen pin: " + path)
    require(source["packages"] == inputs["packages"] and set(inputs["packages"]) == set(PACKAGES) and
            source["original_command_timeout_seconds"] == 2700 and source["retries"] == 0 and
            source["test_threads"] == 2, "original package and budget scope")
    require(decode(files["REPORT_CONTROLS.log"]) == dict(
        status="PASS", pure_controls=39, native_test_executions=0, owner_executions=0,
        model_executions=0, http_requests=0), "original report controls")
    require(b"Ran 8 tests" in files["TEMP_CONTROLS.log"] and
            files["TEMP_CONTROLS.log"].rstrip().endswith(b"OK"), "original temporary-root controls")

    inventory = decode(files["NEXTEST_INVENTORY.json"])
    active, ignored = set(), set()
    suites = inventory["rust-suites"]
    require(len(suites) == 43 and inventory["test-count"] == 1248, "complete inventory counts")
    for binary, suite in suites.items():
        require(suite["binary-id"] == binary and suite["status"] == "listed", "listed suite")
        for name, case in suite["testcases"].items():
            key = (binary, name)
            require(type(case["ignored"]) is bool, "typed ignored status")
            expected = ({"status": "mismatch", "reason": "ignored"} if case["ignored"] else {"status": "matches"})
            require(case["filter-match"] == expected, "only original ignored filtering")
            (ignored if case["ignored"] else active).add(key)
    expected_ignored = inputs["original_ignored"] + inputs["explicit_ignored"]
    require(len(expected_ignored) == len(set(map(tuple, expected_ignored))) == len(ignored) == 18 and
            ignored == set(map(tuple, expected_ignored)) and len(active) == 1230, "original denominators")
    required = set(map(tuple, inputs["required"]))
    require(len(inputs["required"]) == len(required) == 34 and required <= active,
            "exact required identities")
    junit = ET.fromstring(files["ORIGINAL.junit.xml"])
    seen, times = set(), {}
    for case in junit.iter("testcase"):
        key = (case.attrib["classname"], case.attrib["name"])
        require(key not in seen and key in active, "unique actual active JUnit case")
        require(not any(child.tag in {"failure", "error", "skipped", "rerunFailure", "flakyFailure", "rerunError", "flakyError"}
                        for child in case), "no failure, retry or ignored case counted as passed")
        seen.add(key)
        times[key] = case.attrib["time"]
    require(seen == active and all(junit.attrib[key] == value for key, value in
            {"tests": "1230", "failures": "0", "errors": "0", "skipped": "0"}.items()), "whole JUnit")
    full_log = files["logs/complete-seven-original-packages.log"].decode()
    summaries = re.findall(r"Summary\s+\[([^]]+)\]\s+(\d+) tests run: ([^\n]+)", full_log)
    require(len(summaries) == 1 and summaries[0][1:] ==
            ("1230", "1230 passed, 18 skipped"), "raw complete-package summary")
    original_result = decode(files["ORIGINAL_TEST_RESULT.json"])
    require(original_result["counts"] == {"failed": 0, "passed": 1230, "skipped": 18} and
            original_result["inventory_count"] == 1248 and
            len(original_result["ignored_inventory"]) == 18 and set(map(tuple, original_result["ignored_inventory"])) == ignored and
            original_result["junit_ignored_present"] == 0 and original_result["no_test_filters"] is True and
            len(original_result["required"]) == 34 and set(map(tuple, original_result["required"])) == required and
            original_result["retries"] == 0 and
            original_result["summary"] == ["1230", "1230 passed, 18 skipped"], "original native report")
    reported = {}
    for case in original_result["cases"]:
        key = (case["binary_id"], case["name"])
        require(key not in reported and key in active and case["status"] == "passed" and
                case["seconds"] == times[key], "original case report agrees with raw JUnit")
        reported[key] = case
    require(set(reported) == active and "QUALIFICATION.json" not in files,
            "complete native report, no manufactured final qualification")

    frozen = decode(files["FIXTURE_BINARIES.json"])
    initial = decode(files["INITIAL_FIXTURE_BINARIES.json"])
    production = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                  "hepta-infer-worker", "test_final_use_issuer"}
    require(set(initial) == production and set(frozen) == production | {"test:" + name for name in suites},
            "six production and all 43 test binaries")
    for entry in frozen.values():
        require(entry["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", entry["sha256"]), "binary identity")
    for phase in ["AFTER_NATIVE_TESTS.json", "AFTER_EXPLICIT_PARENT_0.json", "AFTER_EXPLICIT_PARENT_1.json"]:
        require(decode(files[phase]) == frozen, "all 49 frozen identities unchanged: " + phase)
    initial_changed = sorted(name for name in initial if initial[name] != frozen[name])
    bindings = decode(files["NEXTEST_EXECUTABLE_BINDINGS.json"])
    require(bindings["metadata_sha256"] == sha(files["NEXTEST_INVENTORY.json"]) and
            set(bindings["tests"]) == set(suites) and set(bindings["production"]) == production - {"codex"},
            "actual metadata binding sets")
    for name, suite in suites.items():
        require(bindings["tests"][name] == {
            "binary_name": suite["binary-name"], "case_count": len(suite["testcases"]), "cwd": suite["cwd"],
            "kind": suite["kind"], "package_id": suite["package-id"], "path": suite["binary-path"]},
            "actual test metadata: " + name)
        require(frozen["test:" + name]["path"] == suite["binary-path"], "frozen actual test path")
    build = inventory["rust-build-meta"]
    for name, bound in bindings["production"].items():
        require(bound["entry"] in build["non-test-binaries"][bound["package_id"]] and
                bound["entry"]["kind"] == "bin-exe" and bound["entry"]["name"] == name and
                str(PurePosixPath(build["target-directory"]) / bound["entry"]["path"]) == frozen[name]["path"],
                "actual production metadata: " + name)
    parents = inputs["explicit_parents"]
    require(len(parents) == len({(p["binary_id"], p["case"]) for p in parents}) == 4 and
            len(bindings["explicit"]) == 4, "four distinct retained parent identities")
    for parent, bound in zip(parents, bindings["explicit"]):
        require(bound["profile"] == parent and
                bound["binary_path"] == suites[parent["binary_id"]]["binary-path"] and
                bound["cwd"] == suites[parent["binary_id"]]["cwd"], "original parent binary binding")
    require((parents[1]["binary_id"], parents[1]["case"]) == FAILED_PARENT, "original failed parent identity")
    parent0 = decode(files["EXPLICIT_PARENT_0.json"])
    require(parent0["binary_id"] == parents[0]["binary_id"] and parent0["case"] == parents[0]["case"] and
            parent0["exact_parent_executions"] == 1 and parent0["passed"] == 1 and parent0["failed"] == 0 and
            parent0["ignored"] == 0 and parent0["filtered_out"] == 2, "original first parent report")
    parent_logs = [files[f"logs/explicit-parent-{i}.log"].decode() for i in range(2)]
    for index, (passed, failed, expected_status) in enumerate([(1, 0, "ok"), (0, 1, "FAILED")]):
        profile = parents[index]
        log = parent_logs[index]
        require(re.findall(r"^test " + re.escape(profile["case"]) + r" \.\.\. (ok|FAILED)$", log, re.M) ==
                [expected_status], "exact one parent result: " + str(index))
        require(re.findall(r"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", log, re.M) ==
                [(str(passed), str(failed), "0", "0", "2")], "exact parent denominator: " + str(index))
    require(FAILURE_TEXT in parent_logs[1] and
            "EXPLICIT_PARENT_1.json" not in files and
            not any(name.startswith(("EXPLICIT_PARENT_2", "EXPLICIT_PARENT_3", "AFTER_EXPLICIT_PARENT_2", "AFTER_EXPLICIT_PARENT_3",
                                     "logs/explicit-parent-2", "logs/explicit-parent-3")) for name in files),
            "original failure and unexecuted later parents preserved")
    issuer = files["FROZEN_test_final_use_issuer.bin"]
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] == 510480 and
            sha(issuer) == frozen["test_final_use_issuer"]["sha256"], "actual retained issuer ELF")

    execution = decode(files["EXECUTION.json"])
    commands = execution["commands"]
    require([(row["name"], row["exit_code"]) for row in commands] == [
        ("preflight-format", 0), ("fixture-binaries", 0), ("cargo-metadata", 0),
        ("complete-test-inventory", 0), ("complete-seven-original-packages", 0),
        ("explicit-parent-0", 0), ("explicit-parent-1", 101)], "actual phase order and exits")
    package_args = [arg for package in PACKAGES for arg in ("-p", package)]
    require(commands[4]["argv"] == ["just", "test", "--locked", *package_args,
            "--test-threads", "2", "--retries", "0"], "complete original native command")
    require(commands[0]["argv"] == ["just", "fmt", "--check", "--base", FORMAT_BASE], "actual preflight command")
    expected_env = {"CARGO_BIN_EXE_" + name: frozen[name]["path"] for name in production - {"codex"}}
    expected_env["RUST_MIN_STACK"] = "8388608"
    for index in range(2):
        require(commands[5 + index]["argv"] == [bindings["explicit"][index]["binary_path"], "--exact",
                parents[index]["case"], "--ignored", "--nocapture"] and
                commands[5 + index]["environment_overrides"] == expected_env,
                "exact original same-binary parent invocation")
    for command in commands:
        require(decode(files["logs/" + command["name"] + ".json"]) == command, "command receipt agrees")
        intent = decode(files["logs/" + command["name"] + ".intent.json"])
        require(intent["argv"] == command["argv"] and intent["name"] == command["name"], "original command intent")
        require(math.isfinite(command["wall_seconds"]) and command["wall_seconds"] >= 0 and
                math.isfinite(command["child_cpu_seconds"]) and command["child_cpu_seconds"] >= 0, "actual bounded cost observations")
    require(execution["status"] == "incomplete" and execution["preservation_errors"] == [] and
            execution["original_exception"]["type"] == "ValueError" and
            execution["original_exception"]["message"] == "explicit same-binary parent failed: " + FAILED_PARENT[1], "original failure preserved")
    require(decode(files["CHANGED_PATHS.json"]) == [] and not files["FINAL_DIFF.patch"] and
            not files["INDEX_DIFF.patch"], "source unchanged at failure")
    temp = decode(files["TEMP_ROOT.json"])
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None and
            temp["created"] == {"device": 2049, "inode": 4753561, "mode": "0o700", "path": "/tmp/hc-01l_28ip",
                                "path_bytes": 16, "uid": 1001}, "actual owned temporary-root cleanup")
    job_log = (folder / "FULL_JOB.log").read_bytes()
    require(len(job_log) == 151417 and sha(job_log) ==
            "3731b1b76d5a3ae19e0d722c66ae45beb1c40d674f4b49357ddf33d59e292c3f" and
            FAILURE_TEXT.encode() in job_log, "fixed complete original GitHub job log")
    return {
        "schema": "historical_d5_linux_failure_readback_v1", "readback_passed": True,
        "native_qualification_passed": False, "original_run": 46761523135, "original_job": 143051074235,
        "original_artifact": 15549076138, "original_zip": identity(raw), "full_job_log": identity(job_log),
        "source_git_input": identity(git_raw),
        "source_git_expectation_provenance": "Selected paths retained from the prior artifact plus the seven new qualifier files; every current blob/size/mode is from the actual full current Git API tree. This selected metadata is not represented as the raw API response.",
        "source_commit": COMMIT, "source_tree": TREE, "product_source": PRODUCT,
        "members": len(names), "manifest_files": len(manifest), "selected_git_sources": len(source_files),
        "declared_retained_expected_git_source_sets_equal": True, "source_pins": len(pins["files"]),
        "ordinary": {"inventory": 1248, "passed": 1230, "failed": 0, "ignored": 18,
                     "required_passed": 34, "required_failed": 0, "suite_count": 43, "seconds": summaries[0][0],
                     "required": [{"binary_id": key[0], "name": key[1], "seconds": times[key],
                                   "status": "passed"} for key in sorted(required)]},
        "explicit": [
            {"binary_id": p["binary_id"], "case": p["case"],
             "status": ("passed" if i == 0 else "failed" if i == 1 else "NOT_REACHED"),
             **({"passed": 1 if i == 0 else 0, "failed": i, "ignored": 0, "filtered_out": 2,
                 "log": identity(files[f"logs/explicit-parent-{i}.log"])} if i < 2 else {}),
             **({"original_error": FAILURE_TEXT} if i == 1 else {})}
            for i, p in enumerate(parents)],
        "not_reached": [p["case"] for p in parents[2:]] + ["just fix", "final just fmt"],
        "binaries": {"initial": 6, "frozen": 49, "test_metadata_bindings": 43, "production_metadata_bindings": 5,
                     "unchanged_after_complete_native_tests": True, "unchanged_after_parent_0": True,
                     "unchanged_after_parent_1_failure": True, "initial_to_freeze_changed": initial_changed,
                     "retained_issuer": identity(issuer), "other_executable_bytes_retained": False},
        "commands": commands, "wrapper_wall_seconds": execution["complete_wall_seconds"], "cost_scope": execution["scope"],
        "temporary_root": temp, "outer_logs": {name: identity(data) for name, data in outer_bytes.items()},
        "limitations": [
            "Linux artifact only; other platform and historical failures remain separate.",
            "No archived code, model, native test or Memory write is executed by this reader.",
            "Source scope is 568 selected raw files, not the whole repository dependency closure.",
            "Parent 1 reached an invalid context limit after its prior assertions. Complete returned Memory records, owner head and cold database bytes from that successful prefix were not archived.",
            "The later revoke/cold-memory checks of parent 1 and the wrong-cut and live-Worker parents did not run to completion. This is not a complete live chain or a native qualification pass.",
        ],
        "reader": identity(Path(__file__).read_bytes()),
    }



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = verify(args.folder)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"readback_passed": True, "native_qualification_passed": False,
                      "selected_git_sources": 568, "passed": 1230, "failed": 0,
                      "explicit_parents_executed": 2, "explicit_parents_failed": 1, "output": str(args.output)}))
