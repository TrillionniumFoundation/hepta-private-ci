#!/usr/bin/env python3
"""Read one fixed failed D6 artifact; never execute archived source or binaries."""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

COMMIT = "56a97cb539a7d3d8ddc271b6de402f20210c7657"
TREE = "761dcd46a87ec9a36e45868a254c0fc22dc30193"
PRODUCT = "d83a9b0b17ac34461506d1a9be552932e09f1033"
FORMAT_BASE = "6d9b4a0b8befbb2a09d0377b0fc9744534a09125"
ZIP_SHA = "a3343dd8ad7119bb9d82afa8c5358f8d265c5dfc59fd783cb939795f7a4ac94a"
GIT_INPUT_SHA = "5858775b5678f2139321e84f570c4311298359f39f6025323eec3fa7f59ee654"
FULL_TREE_SHA = "269c895d5a6e0ee1242d7ddc95f05acdc592af09afcb9a53413978e9a6fdb561"
PREFIX = "dev-native-owner-worker-native-e6/"
QUALIFIER = "qualification/dev-native-owner-worker-native-e6-20261201-fadf/"
FAILED_CASE = (
    "codex-hepta-infer-worker-host",
    "native_app_server::tests::real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone",
)
FAILURE_TEXT = 'Error: "missing actual thread/read terminal correlation"'
PACKAGES = [
    "codex-hepta-neuron", "codex-hepta-agentd", "codex-skills-extension", "codex-utils-pty",
    "codex-http-client", "codex-hepta-infer-worker-host", "codex-hepta-memory",
    "codex-hepta-infer-core",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def identity(data):
    return {"bytes": len(data), "sha256": sha(data), "git_blob": git_blob(data)}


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


def verify(folder, full_tree_path):
    raw = (folder / "ORIGINAL.zip").read_bytes()
    require(len(raw) == 3333392 and sha(raw) == ZIP_SHA, "fixed original ZIP")
    git_raw = (folder / "ARTIFACT_SOURCE_EXPECTATIONS.json").read_bytes()
    require(sha(git_raw) == GIT_INPUT_SHA, "fixed pre-execution source expectations")
    git = decode(git_raw)
    full_tree_raw = gzip.decompress(full_tree_path.read_bytes())
    require(len(full_tree_raw) == 3658695 and sha(full_tree_raw) == FULL_TREE_SHA,
            "actual complete Git API raw response")
    full_tree = decode(full_tree_raw)
    require(full_tree["sha"] == TREE and full_tree["truncated"] is False and
            len(full_tree["tree"]) == 12788, "complete actual tree identity and no truncation")
    tree_entries = {row["path"]: row for row in full_tree["tree"]}
    require(len(tree_entries) == 12788, "unique complete Git paths")
    require((git["commit"], git["tree"], git["complete_tree_entries"],
             git["complete_tree_truncated"]) == (COMMIT, TREE, 12788, False), "Git epoch")
    require(git["actual_full_git_api"]["response"] == identity(full_tree_raw) and
            git["actual_full_git_api"]["url"].endswith("/" + TREE + "?recursive=1") and
            git["selection_provenance"]["prior_paths_retained"] == 568 and
            git["selection_provenance"]["current_selected_paths"] == 596 and
            git["selection_provenance"]["native_result_inferred"] is False,
            "pre-execution source selection and raw Git provenance")

    with zipfile.ZipFile(folder / "ORIGINAL.zip") as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == len(set(names)) == 635, "unique exact ZIP member set")
        require(sum(entry.file_size for entry in infos) <= 64 * 1024 * 1024, "expanded bound")
        for entry in infos:
            path = PurePosixPath(entry.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in entry.filename
                    and path.as_posix() == entry.filename and not entry.flag_bits & 1,
                    "ordinary canonical archive path")
            require(not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16), "file member")
        files = {name[len(PREFIX):]: archive.read(name) for name in names if name.startswith(PREFIX)}
        outer = {name: archive.read(name) for name in names if not name.startswith(PREFIX)}
    outside = {
        "dev-native-owner-tmp-controls.log": "TEMP_CONTROLS.log",
        "dev-native-owner-report-controls.log": "REPORT_CONTROLS.log",
        "dev-native-owner-core-scope-controls.log": "CORE_SCOPE_CONTROLS.log",
    }
    require(set(outer) == set(outside), "exact outside-prefix members")
    for name, retained in outside.items():
        require(outer[name] == files[retained], "outer control matches retained original")
    manifest = decode(files["MANIFEST.json"])
    require(len(manifest) == 631 and set(manifest) == set(files) - {"MANIFEST.json"}, "full manifest set")
    for name, expected in manifest.items():
        require({"bytes": len(files[name]), "sha256": sha(files[name])} == expected, "manifest: " + name)

    source = decode(files["SOURCE.json"])
    require((source["commit"], source["tree"], source["product_source"], source["format_base"]) ==
            (COMMIT, TREE, PRODUCT, FORMAT_BASE), "source epochs")
    source_files = {name[len("SOURCE_BEFORE/"):]: data for name, data in files.items()
                    if name.startswith("SOURCE_BEFORE/")}
    require(len(source_files) == 596 and set(source_files) == set(source["files"]) == set(git["files"]),
            "exact declared, retained and expected Git source sets")
    for path, data in source_files.items():
        expected, actual = git["files"][path], tree_entries[path]
        require(sha(data) == source["files"][path] and git_blob(data) == expected["git_blob"] == actual["sha"] and
                len(data) == expected["bytes"] == actual["size"] and actual["type"] == "blob" and
                expected["mode"] == actual["mode"], "actual Git source: " + path)
    inputs = decode(source_files[QUALIFIER + "INPUTS.json"])
    pins = decode(source_files[QUALIFIER + "SOURCE_PINS.json"])
    require(source["source_pins"] == pins and len(pins["files"]) == 118 and
            pins["product_source"] == inputs["product_source"] == PRODUCT and
            pins["format_base"] == inputs["format_base"] == FORMAT_BASE, "exact frozen pins")
    for path, expected in pins["files"].items():
        require(identity(source_files[path]) == expected, "frozen pin: " + path)
    require(source["packages"] == inputs["packages"] and set(inputs["packages"]) == set(PACKAGES) and
            source["original_command_timeout_seconds"] == 2700 and source["retries"] == 0 and
            source["test_threads"] == 2, "eight complete packages and unchanged budgets")
    require(decode(files["REPORT_CONTROLS.log"]) == dict(
        status="PASS", pure_controls=39, native_test_executions=0, owner_executions=0,
        model_executions=0, http_requests=0), "original report controls")
    require(decode(files["CORE_SCOPE_CONTROLS.log"]) == dict(
        status="PASS", pure_controls=10, inputs_sha256=sha(source_files[QUALIFIER + "INPUTS.json"]),
        native_test_executions=0, owner_executions=0, model_executions=0, http_requests=0),
        "complete core controls bind final INPUTS bytes")
    require(b"Ran 8 tests" in files["TEMP_CONTROLS.log"] and
            files["TEMP_CONTROLS.log"].rstrip().endswith(b"OK"), "temporary-root controls")

    inventory = decode(files["NEXTEST_INVENTORY.json"])
    cargo = decode(files["CARGO_METADATA.json"])
    cargo_packages = {row["id"]: row["name"] for row in cargo["packages"]}
    active, ignored, seen_packages, case_packages = set(), set(), set(), {}
    suites = inventory["rust-suites"]
    require(len(suites) == 45 and inventory["test-count"] == 1304, "complete inventory counts")
    for binary, suite in suites.items():
        package = suite["package-name"]
        require(package in PACKAGES and cargo_packages[suite["package-id"]] == package and
                suite["binary-id"] == binary and suite["status"] == "listed", "listed package suite")
        seen_packages.add(package)
        for name, case in suite["testcases"].items():
            key = (binary, name)
            require(key not in case_packages and type(case["ignored"]) is bool, "unique typed inventory case")
            expected = ({"status": "mismatch", "reason": "ignored"} if case["ignored"] else {"status": "matches"})
            require(case["filter-match"] == expected, "only frozen ignored filtering")
            (ignored if case["ignored"] else active).add(key)
            case_packages[key] = package
    require(seen_packages == set(PACKAGES), "all eight whole packages present")
    expected_ignored = inputs["original_ignored"] + inputs["explicit_ignored"]
    require(len(expected_ignored) == len(set(map(tuple, expected_ignored))) == len(ignored) == 19 and
            ignored == set(map(tuple, expected_ignored)) and len(active) == 1285, "original denominators")
    required = set(map(tuple, inputs["required"]))
    require(len(inputs["required"]) == len(required) == 35 and required <= active and FAILED_CASE in required,
            "exact required identities include the original failure")
    junit = ET.fromstring(files["ORIGINAL.junit.xml"])
    seen, passed, failed, cases = set(), set(), set(), {}
    for case in junit.iter("testcase"):
        key = (case.attrib["classname"], case.attrib["name"])
        require(key not in seen and key in active, "unique actual active JUnit case")
        require(not any(child.tag in {"error", "skipped", "rerunFailure", "flakyFailure", "rerunError", "flakyError"}
                        for child in case), "no retry or ignored case counted as passed")
        failures = case.findall("failure")
        if key == FAILED_CASE:
            require(len(failures) == 1 and failures[0].attrib["message"] == FAILURE_TEXT and
                    failures[0].attrib["type"] == "test failure with exit code 101" and
                    failures[0].text == FAILURE_TEXT, "original exact failure text and exit")
            failed.add(key)
        else:
            require(not failures, "only the original case failed")
            passed.add(key)
        seen.add(key)
        cases[key] = {"seconds": case.attrib["time"], "status": "failed" if failures else "passed"}
    require(seen == active and failed == {FAILED_CASE} and len(passed) == 1284 and
            all(junit.attrib[key] == value for key, value in
                {"tests": "1285", "failures": "1", "errors": "0", "skipped": "0"}.items()), "whole failed JUnit")
    complete_log = files["logs/complete-eight-original-and-core-packages.log"].decode()
    summaries = re.findall(r"Summary\s+\[([^]]+)\]\s+(\d+) tests run: ([^\n]+)", complete_log)
    require(len(summaries) == 1 and summaries[0][1:] ==
            ("1285", "1284 passed, 1 failed, 19 skipped") and FAILURE_TEXT in complete_log,
            "raw complete-package failure and summary")
    require("ORIGINAL_TEST_RESULT.json" not in files and "QUALIFICATION.json" not in files and
            not any(name.startswith(("EXPLICIT_PARENT_", "AFTER_EXPLICIT_PARENT_", "logs/explicit-parent-"))
                    for name in files), "no success report or unexecuted privileged parent fabricated")

    frozen = decode(files["FIXTURE_BINARIES.json"])
    initial = decode(files["INITIAL_FIXTURE_BINARIES.json"])
    production = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                  "hepta-infer-worker", "test_final_use_issuer"}
    require(set(initial) == production and len(frozen) == 51 and
            set(frozen) == production | {"test:" + name for name in suites}, "six production and 45 test binaries")
    for entry in frozen.values():
        require(entry["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", entry["sha256"]), "binary identity")
    require(decode(files["AFTER_NATIVE_TESTS.json"]) == frozen, "all 51 frozen identities unchanged after failure")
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
        require(bound["profile"] == parent and (parent["binary_id"], parent["case"]) in ignored and
                bound["binary_path"] == suites[parent["binary_id"]]["binary-path"] and
                bound["cwd"] == suites[parent["binary_id"]]["cwd"], "original unexecuted parent binary binding")
    issuer = files["FROZEN_test_final_use_issuer.bin"]
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] == 510480 and
            sha(issuer) == frozen["test_final_use_issuer"]["sha256"] and issuer.startswith(b"\x7fELF"),
            "actual retained issuer ELF")

    execution = decode(files["EXECUTION.json"])
    commands = execution["commands"]
    require([(row["name"], row["exit_code"]) for row in commands] == [
        ("preflight-format", 0), ("fixture-binaries", 0), ("cargo-metadata", 0),
        ("complete-test-inventory", 0), ("complete-eight-original-and-core-packages", 100)],
        "actual phase order and exits")
    package_args = [arg for package in PACKAGES for arg in ("-p", package)]
    require(commands[4]["argv"] == ["just", "test", "--locked", *package_args,
            "--test-threads", "2", "--retries", "0"], "complete eight-package native command")
    require(commands[0]["argv"] == ["just", "fmt", "--check", "--base", FORMAT_BASE], "actual preflight")
    require(commands[3]["argv"][4:] == ["cargo", "nextest", "list", "--locked", *package_args,
            "--cargo-metadata", commands[2]["argv"][3], "--message-format", "json"], "complete native inventory command")
    for command in commands:
        require(decode(files["logs/" + command["name"] + ".json"]) == command, "command receipt agrees")
        intent = decode(files["logs/" + command["name"] + ".intent.json"])
        require(intent["argv"] == command["argv"] and intent["name"] == command["name"], "original command intent")
        require(math.isfinite(command["wall_seconds"]) and command["wall_seconds"] >= 0 and
                math.isfinite(command["child_cpu_seconds"]) and command["child_cpu_seconds"] >= 0,
                "actual bounded cost observations")
    require(execution["status"] == "incomplete" and execution["preservation_errors"] == [] and
            execution["original_exception"]["type"] == "ValueError" and
            execution["original_exception"]["message"] == "complete original package command failed", "original failure preserved")
    require(decode(files["CHANGED_PATHS.json"]) == [] and not files["FINAL_DIFF.patch"] and
            not files["INDEX_DIFF.patch"], "preserved source diffs unchanged at failure")
    temp = decode(files["TEMP_ROOT.json"])
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None and
            temp["created"] == {"device": 2049, "inode": 4753616, "mode": "0o700", "path": "/tmp/hc-wx63ueu7",
                                "path_bytes": 16, "uid": 1001} and
            temp["parent"] == {"canonical": True, "mode": "0o1777", "path": "/tmp"}, "actual owned TMP cleanup")
    job_log = (folder / "FULL_JOB.log").read_bytes()
    require(len(job_log) == 149496 and sha(job_log) ==
            "3e38152f51e1d7e363c7eccfa017bcc3b23b83743295dd24b405e18ff3462281" and
            FAILED_CASE[1].encode() in job_log and b"1284 passed, 1 failed, 19 skipped" in job_log,
            "fixed complete original GitHub job log")
    artifacts = decode((folder / "ARTIFACTS.json").read_bytes())
    require(artifacts["total_count"] == 1 and len(artifacts["artifacts"]) == 1, "one original artifact")
    artifact = artifacts["artifacts"][0]
    require((artifact["id"], artifact["size_in_bytes"], artifact["digest"],
             artifact["workflow_run"]["id"], artifact["workflow_run"]["head_sha"]) ==
            (15556255549, 3333392, "sha256:" + ZIP_SHA, 46773983623, COMMIT), "original artifact API binding")
    jobs = decode((folder / "FOURTH_AUTOMATIC_JOBS.json").read_bytes())["jobs"]
    require(len(jobs) == 1 and jobs[0]["id"] == 143094526128 and jobs[0]["status"] == "completed" and
            jobs[0]["conclusion"] == "failure" and jobs[0]["completed_at"] == "2026-12-02T00:20:01Z",
            "original terminal job API")

    package_counts = {p: {"passed": 0, "failed": 0, "ignored": 0} for p in PACKAGES}
    for label, group in [("passed", passed), ("failed", failed), ("ignored", ignored)]:
        for key in group:
            package_counts[case_packages[key]][label] += 1
    return {
        "schema": "historical_d6_linux_failure_readback_v1", "readback_passed": True,
        "native_qualification_passed": False, "original_run": 46773983623, "original_job": 143094526128,
        "original_artifact": 15556255549, "original_zip": identity(raw), "full_job_log": identity(job_log),
        "source_git_input": identity(git_raw), "actual_full_git_api": identity(full_tree_raw),
        "full_git_api_source": git["actual_full_git_api"]["url"], "full_git_tree_entries": 12788,
        "source_commit": COMMIT, "source_tree": TREE, "product_source": PRODUCT,
        "members": len(names), "manifest_files": len(manifest), "selected_git_sources": len(source_files),
        "declared_retained_expected_actual_git_source_sets_equal": True, "source_pins": len(pins["files"]),
        "ordinary": {"inventory": 1304, "passed": 1284, "failed": 1, "ignored": 19,
                     "required_passed": len(required & passed), "required_failed": len(required & failed),
                     "suite_count": 45, "seconds": summaries[0][0], "packages": package_counts,
                     "ignored_identities": [list(key) for key in sorted(ignored)],
                     "required": [{"binary_id": key[0], "name": key[1], **cases[key]} for key in sorted(required)],
                     "failure": {"binary_id": FAILED_CASE[0], "name": FAILED_CASE[1],
                                 "original_error": FAILURE_TEXT, **cases[FAILED_CASE]}},
        "explicit": [{"binary_id": p["binary_id"], "case": p["case"], "status": "NOT_REACHED"} for p in parents],
        "not_reached": [p["case"] for p in parents] + ["just fix", "final just fmt"],
        "binaries": {"initial": 6, "frozen": 51, "test_metadata_bindings": 45, "production_metadata_bindings": 5,
                     "unchanged_after_complete_native_tests_failure": True, "initial_to_freeze_changed": initial_changed,
                     "retained_issuer": identity(issuer), "other_executable_bytes_retained": False},
        "commands": commands, "wrapper_wall_seconds": execution["complete_wall_seconds"], "cost_scope": execution["scope"],
        "temporary_root": temp, "outer_logs": {name: identity(data) for name, data in outer.items()},
        "limitations": [
            "This Linux artifact remains a native qualification failure. Other platforms and historical failures remain separate.",
            "No archived code, model, native test or Memory write is executed by this reader.",
            "Source scope is 596 retained raw files matched to the actual complete Git tree; this is not the whole repository dependency closure.",
            "All four explicit privileged parents, their live Worker/owner/cold-Memory chain, and final fix/fmt were not reached.",
            "The failed recovery matrix does not prove all ten history cases executed. The original missing-correlation error is preserved without inferring its cause.",
            "Only issuer executable bytes are retained; the other 50 executable entries provide observed paths, sizes and hashes.",
        ],
        "reader": identity(Path(__file__).read_bytes()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--git-tree", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.folder, args.git_tree)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"readback_passed": True, "native_qualification_passed": False,
                      "selected_git_sources": 596, "passed": 1284, "failed": 1, "ignored": 19,
                      "explicit_parents_executed": 0, "output": str(args.output)}))
