#!/usr/bin/env python3
"""Read fixed historical artifacts only; never import or execute their code."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile


COMMIT = "674d37b241e814ec241f95dc234a355da1db7fe8"
TREE = "336dcdab2de3afe60c0719dc1f17dd9c637ebaed"
PRODUCT = "66f5a6f035308c2538fd99fe583629ce8c97aaba"
FORMAT_BASE = "a468dec1a7b91e39c82b82f989c292853ce87294"
ZIP_SHA = "c325884326c2f1249c240d57c5ecbb054aea98e2b8ba5f1429f7f7342d75bc35"
GIT_INPUT_SHA = "517a6a71e0e94d478b20ed74286cdccd004cbf1070ce1295f54b3ffff9b56bcb"
PREFIX = "dev-native-owner-worker-native-e2/"
QUALIFIER = "qualification/dev-native-owner-worker-native-e2-20261201-fadf/"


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


def decode(data):
    return json.loads(data, object_pairs_hook=unique_object)


def identity(data):
    return {"bytes": len(data), "sha256": sha(data), "git_blob": git_blob(data)}


def verify(folder):
    raw = (folder / "ORIGINAL.zip").read_bytes()
    require(len(raw) == 2696989 and sha(raw) == ZIP_SHA, "original ZIP identity")
    git_raw = (folder / "SOURCE_GIT_INPUT.json").read_bytes()
    require(sha(git_raw) == GIT_INPUT_SHA, "selected actual Git response identity")
    git = decode(git_raw)
    require((git["commit"], git["tree"], git["complete_tree_entries"],
             git["complete_tree_truncated"]) == (COMMIT, TREE, 12749, False), "Git epoch")
    with zipfile.ZipFile(folder / "ORIGINAL.zip") as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == len(set(names)) == 590, "unique original ZIP members")
        require(sum(entry.file_size for entry in infos) <= 64 * 1024 * 1024, "expanded bound")
        for entry in infos:
            path = PurePosixPath(entry.filename)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in entry.filename,
                    "unsafe member path")
            require(not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16), "file member")
        files = {name[len(PREFIX):]: archive.read(name) for name in names if name.startswith(PREFIX)}
        outer = {name: identity(archive.read(name)) for name in names if not name.startswith(PREFIX)}
        require(set(outer) == {"dev-native-owner-tmp-controls.log", "dev-native-owner-report-controls.log"},
                "outside-prefix members")
    manifest = decode(files["MANIFEST.json"])
    require(len(manifest) == 587 and set(manifest) == set(files) - {"MANIFEST.json"}, "full manifest set")
    for name, expected in manifest.items():
        require({"bytes": len(files[name]), "sha256": sha(files[name])} == expected, "manifest: " + name)
    source = decode(files["SOURCE.json"])
    require((source["commit"], source["tree"], source["product_source"], source["format_base"]) ==
            (COMMIT, TREE, PRODUCT, FORMAT_BASE), "source epochs")
    source_files = {name[len("SOURCE_BEFORE/"):]: data for name, data in files.items()
                    if name.startswith("SOURCE_BEFORE/")}
    require(len(source_files) == 543 and set(source_files) == set(source["files"]) == set(git["files"]),
            "exact declared, retained, and actual Git source sets")
    for path, data in source_files.items():
        expected = git["files"][path]
        require(sha(data) == source["files"][path] and git_blob(data) == expected["git_blob"] and
                len(data) == expected["bytes"] and expected["type"] == "blob", "source: " + path)
    inputs = decode(source_files[QUALIFIER + "INPUTS.json"])
    pins = decode(source_files[QUALIFIER + "SOURCE_PINS.json"])
    require(source["source_pins"] == pins and len(pins["files"]) == 66 and
            pins["product_source"] == inputs["product_source"] == PRODUCT, "exact frozen pins")
    for path, expected in pins["files"].items():
        require(identity(source_files[path]) == expected, "frozen pin: " + path)

    inventory = decode(files["NEXTEST_INVENTORY.json"])
    active, ignored = set(), set()
    suites = inventory["rust-suites"]
    require(len(suites) == 43 and inventory["test-count"] == 1243, "complete inventory counts")
    for binary, suite in suites.items():
        require(suite["binary-id"] == binary and suite["status"] == "listed", "listed suite")
        for name, case in suite["testcases"].items():
            key = (binary, name)
            require(type(case["ignored"]) is bool, "typed ignored case")
            expected_filter = ({"status": "mismatch", "reason": "ignored"} if case["ignored"]
                               else {"status": "matches"})
            require(case["filter-match"] == expected_filter, "only the original ignored filter")
            (ignored if case["ignored"] else active).add(key)
    expected_ignored = inputs["original_ignored"] + inputs["explicit_ignored"]
    require(len(expected_ignored) == 18 and len(active) == 1225 and len(ignored) == 18 and
            ignored == {tuple(row) for row in expected_ignored}, "original ignored identities")
    required = [tuple(row) for row in inputs["required"]]
    require(len(required) == len(set(required)) == 31 and set(required) <= active, "required identities")
    junit = ET.fromstring(files["ORIGINAL.junit.xml"])
    seen, times = set(), {}
    for case in junit.iter("testcase"):
        key = (case.attrib["classname"], case.attrib["name"])
        require(key not in seen and key in active, "unique actual active JUnit case")
        require(not any(child.tag in {"failure", "error", "skipped", "rerunFailure", "flakyFailure"}
                        for child in case), "JUnit not an ordinary one-attempt pass")
        seen.add(key)
        times[key] = case.attrib["time"]
    require(seen == active and all(junit.attrib[key] == value for key, value in
            {"tests": "1225", "failures": "0", "errors": "0", "skipped": "0"}.items()), "whole JUnit")
    result = decode(files["ORIGINAL_TEST_RESULT.json"])
    result_cases = {(row["binary_id"], row["name"]): row for row in result["cases"]}
    require(len(result["cases"]) == len(result_cases) == 1225 and set(result_cases) == active, "result cases")
    require(all(row["status"] == "passed" and row["seconds"] == times[key]
                for key, row in result_cases.items()), "result and JUnit agreement")
    require(result["counts"] == {"passed": 1225, "failed": 0, "skipped": 18} and
            result["inventory_count"] == 1243 and result["junit_ignored_present"] == 0 and
            result["retries"] == 0 and result["no_test_filters"] is True and
            len(result["required"]) == 31 and {tuple(row) for row in result["required"]} == set(required) and
            {tuple(row) for row in result["ignored_inventory"]} == ignored, "reported denominator")
    full_log = files["logs/complete-seven-original-packages.log"].decode()
    summaries = re.findall(r"Summary\s+\[([^]]+)\]\s+(\d+) tests run: ([^\n]+)", full_log)
    require(len(summaries) == 1 and summaries[0][1:] == ("1225", "1225 passed (3 slow), 18 skipped"), "raw summary")

    frozen = decode(files["FIXTURE_BINARIES.json"])
    initial = decode(files["INITIAL_FIXTURE_BINARIES.json"])
    production = {"codex", "codex-hepta-agentd", "hepta-agentd-browser", "hepta-dev-memory-owner",
                  "hepta-infer-worker", "test_final_use_issuer"}
    require(set(initial) == production and set(frozen) == production | {"test:" + name for name in suites},
            "six production and all 43 test binaries")
    for name, entry in frozen.items():
        require(entry["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", entry["sha256"]), "binary identity")
    for name in ("AFTER_NATIVE_TESTS.json", "AFTER_EXPLICIT_PARENT_0.json", "AFTER_EXPLICIT_PARENT_1.json"):
        require(decode(files[name]) == frozen, "post-execution binary unchanged: " + name)
    changed = sorted(name for name in initial if initial[name] != frozen[name])
    require(changed == sorted(production - {"codex"}), "observed initial-to-freeze changes")
    bindings = decode(files["NEXTEST_EXECUTABLE_BINDINGS.json"])
    require(bindings["metadata_sha256"] == sha(files["NEXTEST_INVENTORY.json"]) and
            set(bindings["tests"]) == set(suites) and set(bindings["production"]) == production - {"codex"},
            "actual metadata binding sets")
    for name, suite in suites.items():
        bound = bindings["tests"][name]
        require(bound == {"binary_name": suite["binary-name"], "case_count": len(suite["testcases"]),
                          "cwd": suite["cwd"], "kind": suite["kind"], "package_id": suite["package-id"],
                          "path": suite["binary-path"]}, "test binary metadata: " + name)
        require(frozen["test:" + name]["path"] == suite["binary-path"], "frozen test path")
    build = inventory["rust-build-meta"]
    for name, bound in bindings["production"].items():
        require(bound["entry"] in build["non-test-binaries"][bound["package_id"]] and
                bound["entry"]["kind"] == "bin-exe" and bound["entry"]["name"] == name and
                str(PurePosixPath(build["target-directory"]) / bound["entry"]["path"]) == frozen[name]["path"],
                "actual production binary metadata: " + name)
    issuer = files["FROZEN_test_final_use_issuer.bin"]
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] == 426600 and
            sha(issuer) == frozen["test_final_use_issuer"]["sha256"], "retained issuer executable")

    execution = decode(files["EXECUTION.json"])
    commands = execution["commands"]
    expected_commands = [("preflight-format", 0), ("fixture-binaries", 0), ("cargo-metadata", 0),
                         ("complete-test-inventory", 0), ("complete-seven-original-packages", 0),
                         ("explicit-parent-0", 0), ("explicit-parent-1", 101)]
    require([(row["name"], row["exit_code"]) for row in commands] == expected_commands and
            execution["status"] == "incomplete" and execution["preservation_errors"] == [], "actual failed order")
    packages = [value for package in inputs["packages"] for value in ("-p", package)]
    require(commands[4]["argv"] == ["just", "test", "--locked"] + packages +
            ["--test-threads", "2", "--retries", "0"], "original complete package command")
    parents = inputs["explicit_parents"]
    require(len(parents) == len({(row["binary_id"], row["case"]) for row in parents}) == 4, "four unique parents")
    for index, (profile, bound) in enumerate(zip(parents, bindings["explicit"], strict=True)):
        require(bound["profile"] == profile and bound["binary_path"] == suites[profile["binary_id"]]["binary-path"]
                and bound["cwd"] == suites[profile["binary_id"]]["cwd"], "explicit actual binary binding")
        if index < 2:
            require(commands[5 + index]["argv"] == [bound["binary_path"], "--exact", profile["case"],
                    "--ignored", "--nocapture"], "explicit actual command")
    parent0 = files["logs/explicit-parent-0.log"].decode()
    parent1 = files["logs/explicit-parent-1.log"].decode()
    require("test " + parents[0]["case"] + " ... ok" in parent0 and
            "1 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out" in parent0, "parent0 actual pass")
    require("test " + parents[1]["case"] + " ... FAILED" in parent1 and
            "0 passed; 1 failed; 0 ignored; 0 measured; 2 filtered out" in parent1 and
            "agentd protocol error: dev native record response did not confirm the write" in parent1,
            "parent1 actual failure")
    require(not any(name in files for name in ("EXPLICIT_PARENT_1.json", "EXPLICIT_PARENT_2.json",
            "EXPLICIT_PARENT_3.json", "QUALIFICATION.json")), "no manufactured later success")
    require(decode(files["CHANGED_PATHS.json"]) == [] and not files["FINAL_DIFF.patch"] and
            not files["INDEX_DIFF.patch"], "failure retained with unchanged source")
    temp = decode(files["TEMP_ROOT.json"])
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None and
            temp["created"] == {"device": 16777220, "inode": 12888368600, "mode": "0o700", "path": "/private/tmp/hc-b4xmug34",
                                "path_bytes": 24, "uid": 501}, "actual owned root cleanup")
    require(not any("owner-state" in name or name.endswith(".sqlite") for name in files), "state retention scope")
    return {"schema": "historical_d2_intel_failure_readback_v1", "readback_passed": True,
            "native_qualification_passed": False, "original_run": 46722255971, "original_job": 142910541336,
            "original_artifact": 15531669759, "original_zip": identity(raw), "source_git_input": identity(git_raw),
            "source_commit": COMMIT, "source_tree": TREE, "product_source": PRODUCT,
            "members": len(names), "manifest_files": len(manifest), "selected_git_sources": len(source_files),
            "declared_retained_actual_git_source_sets_equal": True, "source_pins": len(pins["files"]),
            "ordinary": {"inventory": 1243, "passed": 1225, "failed": 0, "ignored": 18,
                         "required_passed": 31, "suite_count": 43, "seconds": summaries[0][0]},
            "explicit": [{"case": parents[0]["case"], "passed": 1, "failed": 0},
                         {"case": parents[1]["case"], "passed": 0, "failed": 1,
                          "log": identity(files["logs/explicit-parent-1.log"])}],
            "not_reached": [parents[2]["case"], parents[3]["case"], "just fix", "final just fmt"],
            "memory_commit_outcome": "UNKNOWN: no retained owner Current/Pending/Ack or database cut",
            "binaries": {"initial": 6, "frozen": 49, "unchanged_after_each_reached_native_phase": True,
                         "initial_to_freeze_changed": changed, "retained_issuer": identity(issuer),
                         "other_executable_bytes_retained": False},
            "commands": commands, "wrapper_wall_seconds": execution["complete_wall_seconds"],
            "cost_scope": execution["scope"], "temporary_root": temp, "outer_logs": outer,
            "limitations": ["Intel Darwin artifact only; other platform and historical failures remain separate.",
                            "No archived code, model, native test, or Memory write executed by this reader.",
                            "Source scope is 543 selected raw files, not the whole repository dependency closure.",
                            "Existing failure does not establish zero writes or a specific inner failure stage."],
            "reader": identity(Path(__file__).read_bytes())}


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
                      "selected_git_sources": 543, "memory_commit_outcome": "UNKNOWN", "output": str(args.output)}))
