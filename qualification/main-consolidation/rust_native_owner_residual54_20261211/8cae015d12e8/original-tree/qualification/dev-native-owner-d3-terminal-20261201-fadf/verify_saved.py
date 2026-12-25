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


COMMIT = "31df130de5c5244cff52ffc1c8f8b22b59f30b6e"
TREE = "6c36332858d88deb790ae09925be02170a3c613b"
PRODUCT = "d124eb77381dca419a0ceba49167fe251171da82"
FORMAT_BASE = "674d37b241e814ec241f95dc234a355da1db7fe8"
ZIP_SHA = "4590ee3cd5bb8cbf58f9ea610e6865596900e38dbc82367ec0d07a36e989c271"
GIT_INPUT_SHA = "82fea7849dd10f98e207f208b31c9a843d067f0a25958bef4d09ab3c7fb92f73"
PREFIX = "dev-native-owner-worker-native-e3/"
QUALIFIER = "qualification/dev-native-owner-worker-native-e3-20261201-fadf/"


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


def diagnostic_readback(parent_log):
    rows = []
    for line in parent_log.splitlines():
        if "hepta.dev-native-memory.failure-observation.v1" not in line:
            continue
        start = line.find("{")
        require(start >= 0, "diagnostic JSON start")
        row = decode(line[start:])
        require(row["profile"] == "hepta.dev-native-memory.failure-observation.v1" and
                row["write_retry_count"] == 0 and row["recovery_or_training_authority"] is False,
                "bounded diagnostic scope")
        rows.append(row)
    expected_stages = [
        "both_original_results", "owner_before_agent_stop", "agent_stop", "memory_source_files",
        "memory_copy_database_open", "memory_copy_database_result", "memory_copy_database_close",
        "memory_copy_database_open", "memory_copy_database_result", "memory_copy_database_close",
        "memory_copies", "owner_after_agent_stop", "owner_cleanup"]
    require([row["stage"] for row in rows] == expected_stages, "complete original diagnostic sequence")
    observations = [row["observation"] for row in rows]
    attempted = observations[0]
    require(attempted["commit_disposition"] == "UNKNOWN" and
            attempted["inputs_are_explicitly_synthetic"] is True and len(attempted["attempts"]) == 2,
            "two original synthetic results")
    expected_errors = [
        "agentd protocol error: dev_native_record.stage.before_begin.host_state",
        "agentd protocol error: dev_native_record.stage.after_memory_return.generation"]
    for item, expected in zip(attempted["attempts"], expected_errors, strict=True):
        require(sha(item["input_json"].encode()) == item["input_sha256"], "complete input bytes")
        result = item["result"]
        require(result == dict(status="ERROR", message_prefix=expected, message_complete=True,
                               message_bytes=len(expected.encode()), message_sha256=sha(expected.encode())),
                "complete original static error")
    before, after = observations[1], observations[11]
    require(before == after and before["raw_signed_reply_retained"] is False,
            "owner observation unchanged around stop")
    head = before["signed_reply_verified_head"]
    require(head["revision"] == 4 and set(head["phase"]) == {"Pending"} and
            head["phase"]["Pending"]["kind"] == "RememberNativeRecord" and
            head["last_ack"]["pending"]["kind"] == "Bootstrap" and
            head["last_ack"]["mutation_receipt_digest"] is None, "record not acknowledged")
    require(observations[2] == {"status":"CONFIRMED_STOPPED"} and
            observations[12] == {"status":"ORIGINAL_STOP_CHECKS_PASSED"}, "owned process cleanup")
    original = observations[3]
    require(original["source_database_bytes_retained"] is False and
            original["source_database_opened_in_sqlite"] is False, "source database observation scope")
    original_files = {row["name"]:row for row in original["files"]}
    require(len(original_files) == len(original["files"]) == 7, "original file family identities")
    active = bytes(original_files[".cognitive-active-v1"]["active_pointer_bytes"]).decode().strip()
    require(active.startswith("cognitive_recovered_v1_") and active.endswith(".sqlite3"),
            "actual recovered active pointer")
    results = [observations[5], observations[8]]
    for offset, result in [(4,results[0]),(7,results[1])]:
        require(observations[offset] == {"database":result["database"],"status":"INTENT"} and
                observations[offset+2] == {"database":result["database"],"status":"CLOSED"} and
                result["complete_memory_rows"] is True and result["full_canonical_cut_computed"] is False,
                "each copy opened, reported and closed")
    require(results[0]["database"] == "cognitive_1.sqlite3" and
            results[0]["source_memory_node_edge_counts"] == [0,0,0,0] and
            results[0]["first_three_memory_id_revision_sha256_verification_rows"] == [],
            "old database copy is empty")
    stored_rows = results[1]["first_three_memory_id_revision_sha256_verification_rows"]
    require(results[1]["database"] == active and
            results[1]["source_memory_node_edge_counts"] == [1,1,0,0] and len(stored_rows) == 1 and
            stored_rows[0][1:] == [1,attempted["attempts"][1]["input_sha256"],"provisional"],
            "active copy retains the second input as one provisional Memory revision")
    require(observations[10] == dict(status="READ_ONLY_COPY_OBSERVATIONS", databases=results,
            source_files_migrated_or_repaired=False, commit_disposition_not_inferred_from_errors=True),
            "copy summary matches immediate observations")
    return {
        "events":rows,
        "result_order":"Logical first/second input order, not a claimed concurrent completion order.",
        "recorded_memory_observation":"The copied active recovered database contains one source and one Provisional Memory row whose content SHA matches the second original synthetic input; owner remains Pending and its last ACK is only Bootstrap.",
        "raw_databases_retained":False, "raw_signed_reply_retained":False,
        "full_canonical_cut_computed":False,
        "signature_scope":"The original fixture reports a verified signed reply head. This reader checks the retained report and fixed source, not an absent raw signature.",
        "old_d2_commit_outcome":"Remains UNKNOWN; this D3 observation is a different run.",
        "unknown_writes_retried":0}



def verify(folder):
    raw = (folder / "ORIGINAL.zip").read_bytes()
    require(len(raw) == 2764774 and sha(raw) == ZIP_SHA, "original ZIP identity")
    git_raw = (folder / "SOURCE_GIT_INPUT.json").read_bytes()
    require(sha(git_raw) == GIT_INPUT_SHA, "selected actual Git response identity")
    git = decode(git_raw)
    require((git["commit"], git["tree"], git["complete_tree_entries"],
             git["complete_tree_truncated"]) == (COMMIT, TREE, 12760, False), "Git epoch")
    with zipfile.ZipFile(folder / "ORIGINAL.zip") as archive:
        infos = archive.infolist()
        names = [entry.filename for entry in infos]
        require(len(names) == len(set(names)) == 600, "unique original ZIP members")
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
    require(len(manifest) == 597 and set(manifest) == set(files) - {"MANIFEST.json"}, "full manifest set")
    for name, expected in manifest.items():
        require({"bytes": len(files[name]), "sha256": sha(files[name])} == expected, "manifest: " + name)
    source = decode(files["SOURCE.json"])
    require((source["commit"], source["tree"], source["product_source"], source["format_base"]) ==
            (COMMIT, TREE, PRODUCT, FORMAT_BASE), "source epochs")
    source_files = {name[len("SOURCE_BEFORE/"):]: data for name, data in files.items()
                    if name.startswith("SOURCE_BEFORE/")}
    require(len(source_files) == 553 and set(source_files) == set(source["files"]) == set(git["files"]),
            "exact declared, retained, and actual Git source sets")
    for path, data in source_files.items():
        expected = git["files"][path]
        require(sha(data) == source["files"][path] and git_blob(data) == expected["git_blob"] and
                len(data) == expected["bytes"] and expected["type"] == "blob", "source: " + path)
    inputs = decode(source_files[QUALIFIER + "INPUTS.json"])
    pins = decode(source_files[QUALIFIER + "SOURCE_PINS.json"])
    require(source["source_pins"] == pins and len(pins["files"]) == 76 and
            pins["product_source"] == inputs["product_source"] == PRODUCT, "exact frozen pins")
    for path, expected in pins["files"].items():
        require(identity(source_files[path]) == expected, "frozen pin: " + path)

    inventory = decode(files["NEXTEST_INVENTORY.json"])
    active, ignored = set(), set()
    suites = inventory["rust-suites"]
    require(len(suites) == 43 and inventory["test-count"] == 1245, "complete inventory counts")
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
    require(len(expected_ignored) == 18 and len(active) == 1227 and len(ignored) == 18 and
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
            {"tests": "1227", "failures": "0", "errors": "0", "skipped": "0"}.items()), "whole JUnit")
    result = decode(files["ORIGINAL_TEST_RESULT.json"])
    result_cases = {(row["binary_id"], row["name"]): row for row in result["cases"]}
    require(len(result["cases"]) == len(result_cases) == 1227 and set(result_cases) == active, "result cases")
    require(all(row["status"] == "passed" and row["seconds"] == times[key]
                for key, row in result_cases.items()), "result and JUnit agreement")
    require(result["counts"] == {"passed": 1227, "failed": 0, "skipped": 18} and
            result["inventory_count"] == 1245 and result["junit_ignored_present"] == 0 and
            result["retries"] == 0 and result["no_test_filters"] is True and
            len(result["required"]) == 31 and {tuple(row) for row in result["required"]} == set(required) and
            {tuple(row) for row in result["ignored_inventory"]} == ignored, "reported denominator")
    full_log = files["logs/complete-seven-original-packages.log"].decode()
    summaries = re.findall(r"Summary\s+\[([^]]+)\]\s+(\d+) tests run: ([^\n]+)", full_log)
    require(len(summaries) == 1 and summaries[0][1:] == ("1227", "1227 passed, 18 skipped"), "raw summary")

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
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] == 510480 and
            sha(issuer) == frozen["test_final_use_issuer"]["sha256"], "retained issuer ELF")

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
            "agentd protocol error: dev_native_record.stage.before_begin.host_state" in parent1,
            "parent1 actual failure")
    require(not any(name in files for name in ("EXPLICIT_PARENT_1.json", "EXPLICIT_PARENT_2.json",
            "EXPLICIT_PARENT_3.json", "QUALIFICATION.json")), "no manufactured later success")
    require(decode(files["CHANGED_PATHS.json"]) == [] and not files["FINAL_DIFF.patch"] and
            not files["INDEX_DIFF.patch"], "failure retained with unchanged source")
    temp = decode(files["TEMP_ROOT.json"])
    require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None and
            temp["created"] == {"device": 66305, "inode": 4753530, "mode": "0o700", "path": "/tmp/hc-9mhnkzpa",
                                "path_bytes": 16, "uid": 1001}, "actual owned root cleanup")
    require(not any("owner-state" in name or name.endswith(".sqlite") for name in files), "state retention scope")
    return {"schema": "historical_d3_linux_failure_readback_v1", "readback_passed": True,
            "native_qualification_passed": False, "original_run": 46738735141, "original_job": 142969669362,
            "original_artifact": 15536899472, "original_zip": identity(raw), "source_git_input": identity(git_raw),
            "source_commit": COMMIT, "source_tree": TREE, "product_source": PRODUCT,
            "members": len(names), "manifest_files": len(manifest), "selected_git_sources": len(source_files),
            "declared_retained_actual_git_source_sets_equal": True, "source_pins": len(pins["files"]),
            "ordinary": {"inventory": 1245, "passed": 1227, "failed": 0, "ignored": 18,
                         "required_passed": 31, "suite_count": 43, "seconds": summaries[0][0]},
            "explicit": [{"case": parents[0]["case"], "passed": 1, "failed": 0},
                         {"case": parents[1]["case"], "passed": 0, "failed": 1,
                          "log": identity(files["logs/explicit-parent-1.log"])}],
            "not_reached": [parents[2]["case"], parents[3]["case"], "just fix", "final just fmt"],
            "memory_commit_outcome": "One matching Provisional row observed in the copied active database; record ACK unconfirmed and owner Pending.",
            "diagnostics": diagnostic_readback(parent1),
            "binaries": {"initial": 6, "frozen": 49, "unchanged_after_each_reached_native_phase": True,
                         "initial_to_freeze_changed": changed, "retained_issuer": identity(issuer),
                         "other_executable_bytes_retained": False},
            "commands": commands, "wrapper_wall_seconds": execution["complete_wall_seconds"],
            "cost_scope": execution["scope"], "temporary_root": temp, "outer_logs": outer,
            "limitations": ["Linux artifact only; other platform and historical failures remain separate.",
                            "No archived code, model, native test, or Memory write executed by this reader.",
                            "Source scope is 553 selected raw files, not the whole repository dependency closure.",
                            "The observed D3 row does not supply raw DB custody, a full canonical cut, or an ACK, and does not resolve the earlier D2 commit outcome."],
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
                      "selected_git_sources": 553, "memory_commit_outcome": result["memory_commit_outcome"], "output": str(args.output)}))
