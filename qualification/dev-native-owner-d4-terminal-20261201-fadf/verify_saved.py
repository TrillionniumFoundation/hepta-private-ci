#!/usr/bin/env python3
"""Verify one fixed failed D4 artifact without executing its source or binaries."""

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile


COMMIT = "002ffead5afa110419d3e429c565112c8ceb5ab8"
TREE = "0543c0a339045702988004cc4662962375ac10fd"
PRODUCT = "9c9b6809f337415c0511d1b69ef7df42ce6d257b"
FORMAT_BASE = "31df130de5c5244cff52ffc1c8f8b22b59f30b6e"
ZIP_SHA = "e6dd1e4ba2e49a097c6aacf3f01b90d2e99d0c3c88ffce1ba5d09edd7ea9cea8"
GIT_INPUT_SHA = "75ba3538c32595ce4d88a3ba88221016408ee4cca40c16e106fd48aea2243b4d"
PREFIX = "dev-native-owner-worker-native-e4/"
QUALIFIER = "qualification/dev-native-owner-worker-native-e4-20261201-fadf/"
FAILED = (
    "codex-hepta-infer-worker-host",
    "native_app_server::tests::remote_memory_tests::native_dev_owner_accepts_actual_sealed_receipt_without_replay_authority",
)
FAILURE_TEXT = 'Error: "dev owner persistence outcome unknown; do not repeat this write"'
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
    require(len(raw) == 2866073 and sha(raw) == ZIP_SHA, "fixed original ZIP")
    git_raw = (folder / "SOURCE_GIT_INPUT.json").read_bytes()
    require(sha(git_raw) == GIT_INPUT_SHA, "fixed derived Git expectations")
    git = decode(git_raw)
    require((git["commit"], git["tree"], git["complete_tree_entries"],
             git["complete_tree_truncated"]) == (COMMIT, TREE, 12769, False), "Git epoch")
    derivation = git["derivation"]
    require(derivation["previous_paths_retained"] == 553 and
            len(derivation["updated_existing_paths"]) == 3 and
            len(derivation["new_product_paths"]) == 1 and
            derivation["product_actual_full_tree_delta"]["source"] == PRODUCT and
            derivation["qualifier_actual_full_tree_delta"]["tree"] == TREE and
            derivation["qualifier_actual_full_tree_delta"]["all_entries_exact"] is True,
            "previous fixed selection and actual whole-tree delta provenance")
    with zipfile.ZipFile(folder / "ORIGINAL.zip") as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == len(set(names)) == 598, "unique exact ZIP member set")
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
    require(len(manifest) == 595 and set(manifest) == set(files) - {"MANIFEST.json"}, "full manifest set")
    for name, expected in manifest.items():
        require({"bytes": len(files[name]), "sha256": sha(files[name])} == expected, "manifest: " + name)
    source = decode(files["SOURCE.json"])
    require((source["commit"], source["tree"], source["product_source"], source["format_base"]) ==
            (COMMIT, TREE, PRODUCT, FORMAT_BASE), "source epochs")
    source_files = {name[len("SOURCE_BEFORE/"):]: data for name, data in files.items()
                    if name.startswith("SOURCE_BEFORE/")}
    require(len(source_files) == 561 and set(source_files) == set(source["files"]) == set(git["files"]),
            "exact declared, retained and expected Git source sets")
    for path, data in source_files.items():
        expected = git["files"][path]
        require(sha(data) == source["files"][path] and git_blob(data) == expected["git_blob"] and
                len(data) == expected["bytes"] and expected["type"] == "blob", "source: " + path)
    inputs = decode(source_files[QUALIFIER + "INPUTS.json"])
    pins = decode(source_files[QUALIFIER + "SOURCE_PINS.json"])
    require(source["source_pins"] == pins and len(pins["files"]) == 84 and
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
    require(len(inputs["required"]) == len(required) == 34 and required <= active and FAILED in required,
            "exact required identities")
    junit = ET.fromstring(files["ORIGINAL.junit.xml"])
    seen, failures, times = set(), {}, {}
    for case in junit.iter("testcase"):
        key = (case.attrib["classname"], case.attrib["name"])
        require(key not in seen and key in active, "unique actual active JUnit case")
        require(not any(child.tag in {"error", "skipped", "rerunFailure", "flakyFailure", "rerunError", "flakyError"}
                        for child in case), "no retry/error/skip disguised as native result")
        failed = case.findall("failure")
        if failed:
            require(key == FAILED and len(failed) == 1, "sole original failed case")
            require(failed[0].attrib == {"message": FAILURE_TEXT, "type": "test failure with exit code 101"}
                    and failed[0].text == FAILURE_TEXT, "exact original generic failure")
            failures[key] = {"attributes": dict(failed[0].attrib), "text": failed[0].text}
        seen.add(key)
        times[key] = case.attrib["time"]
    require(seen == active and set(failures) == {FAILED} and all(junit.attrib[key] == value for key, value in
            {"tests": "1230", "failures": "1", "errors": "0", "skipped": "0"}.items()), "whole JUnit")
    full_log = files["logs/complete-seven-original-packages.log"].decode()
    summaries = re.findall(r"Summary\s+\[([^]]+)\]\s+(\d+) tests run: ([^\n]+)", full_log)
    require(len(summaries) == 1 and summaries[0][1:] ==
            ("1230", "1229 passed, 1 failed, 18 skipped"), "raw complete-package summary")
    require(FAILURE_TEXT in full_log, "original case output retained in the complete command log")
    require("ORIGINAL_TEST_RESULT.json" not in files and "QUALIFICATION.json" not in files,
            "no manufactured report after the complete-command failure")

    frozen = decode(files["FIXTURE_BINARIES.json"])
    initial = decode(files["INITIAL_FIXTURE_BINARIES.json"])
    production = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                  "hepta-infer-worker", "test_final_use_issuer"}
    require(set(initial) == production and set(frozen) == production | {"test:" + name for name in suites},
            "six production and all 43 test binaries")
    for entry in frozen.values():
        require(entry["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", entry["sha256"]), "binary identity")
    require(decode(files["AFTER_NATIVE_TESTS.json"]) == frozen, "all 49 frozen identities unchanged after the failure")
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
    require(not any(name.startswith(("EXPLICIT_PARENT_", "AFTER_EXPLICIT_PARENT_", "logs/explicit-parent-"))
                    for name in files), "no explicit parent reached")
    issuer = files["FROZEN_test_final_use_issuer.bin"]
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] == 510480 and
            sha(issuer) == frozen["test_final_use_issuer"]["sha256"], "actual retained issuer ELF")

    execution = decode(files["EXECUTION.json"])
    commands = execution["commands"]
    require([(row["name"], row["exit_code"]) for row in commands] == [
        ("preflight-format", 0), ("fixture-binaries", 0), ("cargo-metadata", 0),
        ("complete-test-inventory", 0), ("complete-seven-original-packages", 100)], "actual phase order and exits")
    package_args = [arg for package in PACKAGES for arg in ("-p", package)]
    require(commands[-1]["argv"] == ["just", "test", "--locked", *package_args,
            "--test-threads", "2", "--retries", "0"], "complete original native command")
    require(commands[0]["argv"] == ["just", "fmt", "--check", "--base", FORMAT_BASE], "actual preflight command")
    for command in commands:
        require(decode(files["logs/" + command["name"] + ".json"]) == command, "command receipt agrees")
        intent = decode(files["logs/" + command["name"] + ".intent.json"])
        require(intent["argv"] == command["argv"] and intent["name"] == command["name"], "original command intent")
        require(math.isfinite(command["wall_seconds"]) and command["wall_seconds"] >= 0 and
                math.isfinite(command["child_cpu_seconds"]) and command["child_cpu_seconds"] >= 0, "actual bounded cost observations")
    require(execution["status"] == "incomplete" and execution["preservation_errors"] == [] and
            execution["original_exception"]["type"] == "ValueError" and
            execution["original_exception"]["message"] == "complete original package command failed", "original failure preserved")
    require(decode(files["CHANGED_PATHS.json"]) == [] and not files["FINAL_DIFF.patch"] and
            not files["INDEX_DIFF.patch"], "source unchanged at failure")
    temp = decode(files["TEMP_ROOT.json"])
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None and
            temp["created"] == {"device": 2049, "inode": 4753549, "mode": "0o700", "path": "/tmp/hc-l3vkb54u",
                                "path_bytes": 16, "uid": 1001}, "actual owned temporary-root cleanup")
    return {
        "schema": "historical_d4_linux_failure_readback_v1", "readback_passed": True,
        "native_qualification_passed": False, "original_run": 46751094911, "original_job": 143014114357,
        "original_artifact": 15543908204, "original_zip": identity(raw), "source_git_input": identity(git_raw),
        "source_git_expectation_provenance": "Derived from the prior fixed selected-source Git input and independently checked complete product/qualifier Git-tree deltas; not represented as a new API response.",
        "source_commit": COMMIT, "source_tree": TREE, "product_source": PRODUCT,
        "members": len(names), "manifest_files": len(manifest), "selected_git_sources": len(source_files),
        "declared_retained_expected_git_source_sets_equal": True, "source_pins": len(pins["files"]),
        "ordinary": {"inventory": 1248, "passed": 1229, "failed": 1, "ignored": 18,
                     "required_passed": 33, "required_failed": 1, "suite_count": 43, "seconds": summaries[0][0],
                     "failed_case": {"binary_id": FAILED[0], "name": FAILED[1], "seconds": times[FAILED], **failures[FAILED]},
                     "required": [{"binary_id": key[0], "name": key[1], "seconds": times[key],
                                   "status": "failed" if key in failures else "passed"} for key in sorted(required)]},
        "explicit": [{"binary_id": p["binary_id"], "case": p["case"], "status": "NOT_REACHED"} for p in parents],
        "not_reached": [p["case"] for p in parents] + ["just fix", "final just fmt"],
        "binaries": {"initial": 6, "frozen": 49, "test_metadata_bindings": 43, "production_metadata_bindings": 5,
                     "unchanged_after_complete_native_tests": True, "initial_to_freeze_changed": initial_changed,
                     "retained_issuer": identity(issuer), "other_executable_bytes_retained": False},
        "commands": commands, "wrapper_wall_seconds": execution["complete_wall_seconds"], "cost_scope": execution["scope"],
        "temporary_root": temp, "outer_logs": {name: identity(data) for name, data in outer_bytes.items()},
        "limitations": [
            "Linux artifact only; other platform and historical failures remain separate.",
            "No archived code, model, native test or Memory write is executed by this reader.",
            "Source scope is 561 selected raw files, not the whole repository dependency closure.",
            "JUnit retains the generic Unknown error; a generation-mismatch cause is a separate fixed-source analysis, not an inner error observed here.",
            "The four separate-owner parents did not run. This epoch does not establish their Memory writes or ACK outcomes.",
            "The other receipt-rejection ordinary test passed, but the old shared mock envelope can reject before inner receipt validation; that pass alone does not establish those inner rejection paths.",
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
                      "selected_git_sources": 561, "passed": 1229, "failed": 1,
                      "explicit_parents_executed": 0, "output": str(args.output)}))
