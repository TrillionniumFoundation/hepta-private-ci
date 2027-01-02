"""Inspect original failed Rust CI artifacts without executing project code."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-production-ci-original-53267873539")
checks = []


def require(label, condition):
    checks.append({"id": label, "passed": bool(condition)})
    if not condition:
        raise AssertionError(label)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


archive = ROOT / "MAIN554_IDENTITY_ORIGINAL_53267873539.zip"
require("original_zip_pin", pin(archive.read_bytes()) == {
    "bytes": 8850875, "sha256": "5cc17bcde299e0db036b398995cda490a025984778c45d856ff5bc0218ab449d"})
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    require("complete_original_member_set", len(names) == len(set(names)) == 209)
    result_bytes = z.read("RESULT.json")
    require("saved_RESULT_same_original", result_bytes == (ROOT / "RESULT.original.json").read_bytes())
    r = json.loads(result_bytes)
    c = json.loads(z.read("CONTROL_CONFIG.original.json"))
    require("original_failure_preserved", r["status"] == "FAILED_OR_INCOMPLETE")
    require("only_TEST_entered", r["phases_entered"] == ["TEST"] and r["phases_completed"] == [])
    require("retention_complete", r["retention_failed"] is False and not r["secondary"]
            and r["control_source_after_complete"] is True)
    require("all_reported_files", {x["name"] for x in r["file_prefixes"]} == set(names) - {"RESULT.json"})
    for row in r["file_prefixes"]:
        label = row["name"]
        require(label + ".complete", row["closed"] is True and row["fsync_complete"] is True and not row["errors"])
        require(label + ".whole_pin", pin(z.read(label)) == {k: row[k] for k in ("bytes", "sha256")})
    require("47_commands", len(r["commands"]) == 47)
    failed = []
    for command in r["commands"]:
        label = str(command["ordinal"]) + "." + command["name"]
        require(label + ".spawn_and_reap", command["spawn_attempted"] is True
                and command["spawn_returned"] is True and command["group_absent"] is True)
        for stream in ("stdout", "stderr"):
            require(label + "." + stream, command[stream + "_eof"] is True
                    and command[stream + "_observed"] ==
                    {k: command[stream + "_prefix"][k] for k in ("bytes", "sha256")})
        if command["returncode"] != 0:
            failed.append({"name": command["name"], "ordinal": command["ordinal"],
                           "returncode": command["returncode"]})
    require("only_TEST_exit100", failed == [{"name": "TEST", "ordinal": 40, "returncode": 100}])
    require("TEST_stream_original", z.read("040_TEST.stderr") == (ROOT / "TEST.original.stderr").read_bytes()
            and z.read("040_TEST.stdout") == b"")
    prefix = "/home/runner/work/hepta-private-ci/hepta-private-ci/validation/"
    source_prefix = "/home/runner/work/hepta-private-ci/hepta-private-ci/control/"
    build = {row["path"]: {k: row[k] for k in ("bytes", "sha256")} for row in c["build_inputs"]}
    targets = {row["path"]: row for row in c["changes"]}
    require("fixed_snapshot_labels", [s["label"] for s in r["snapshots"]] ==
            ["BASE", "STAGED", "BEFORE_TEST", "FAILURE_AFTER"])
    for snap in r["snapshots"]:
        label = snap["label"]
        require(label + ".complete", snap["complete"] is True and not snap["mismatches"])
        require(label + ".base_HEAD", snap["head_lines"][0] == c["base_commit"] ==
                "554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1")
        require(label + ".changed_paths", snap["changed_paths"] == ([] if label == "BASE" else list(targets)))
        require(label + ".build_count", len(snap["inputs"]) == len(build) == 24)
        for item in snap["inputs"]:
            path = item["path"].removeprefix(prefix)
            require(label + ".input." + path, item["path"].startswith(prefix) and item["pin"] == build[path])
        require(label + ".target_count", len(snap["targets"]) == len(targets) == 2)
        for item in snap["targets"]:
            path = item["path"].removeprefix(prefix)
            require(label + ".target." + path, item["path"].startswith(prefix)
                    and item["pin"] == targets[path]["before" if label == "BASE" else "after"])
    staged = r["snapshots"][1]
    for snap in r["snapshots"][2:]:
        require(snap["label"] + ".unchanged_staged_diff", snap["cached_pin"] == staged["cached_pin"]
                and snap["total_pin"] == staged["total_pin"] and snap["unstaged_pin"]["bytes"] == 0)
    before, after = r["source_observations"], r["source_after"]
    require("eight_control_roles", len(before) == len(after) == 8)
    require("control_before_after_exact", before == after)
    control_map = {item["path"].removeprefix(source_prefix): item for item in before}
    for path, data in targets.items():
        require("executed_postimage." + path, control_map[path]["pin"] == data["after"])
    marker = r["marker"]
    require("marker_source_parent", marker["source_commit"] == "bbeb4dce8a91f18f79caa5e36ae50ff3197c277e")
    require("config_bound", pin(z.read("CONTROL_CONFIG.original.json"))["sha256"] == marker["config_sha256"])
    junit_bytes = (ROOT / "NEXTEST_JUNIT.failure-observation.xml").read_bytes()
    require("original_junit_pin", pin(junit_bytes) == r["failure_junit_observation"]["pin"])
    junit = ET.fromstring(junit_bytes)
    cases = junit.findall(".//testcase")
    require("junit_319_cases", len(cases) == int(junit.attrib["tests"]) == 319)
    bad = [x for x in cases if x.find("failure") is not None]
    fail_name = "owner_service::tests::owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen"
    require("one_original_failed_test", len(bad) == 1 and bad[0].attrib["name"] == fail_name)
    require("original_framework_retry_retained", bad[0].find("rerunFailure") is not None)
    added = ["evaluated_dispositions_bind_both_actual_manifest_generations",
             "evaluated_dispositions_bind_proposer_and_metric_cell",
             "exact_evaluation_keeps_original_retain_quarantine_and_rollback_path"]
    for name in added:
        matches = [x for x in cases if x.attrib["name"] == "plasticity_owner::tests::" + name]
        require("new_regression." + name, len(matches) == 1 and len(list(matches[0])) == 0)
    plain = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", z.read("040_TEST.stderr").decode())
    require("original_nextest_summary", "319 tests run: 318 passed, 1 failed, 1 skipped" in plain)
summary = {"schema": "hepta.main554.rust-failure.saved-review.v1", "saved_review_status": "PASS",
    "original_run_status": "FAILURE", "run_id": 53267873539, "job_id": 164961418359,
    "original_rust_replays": 0, "original_test_exit": 100, "tests_run": 319,
    "passed": 318, "failed": 1, "skipped_reported_by_nextest": 1,
    "new_binding_tests_passed": added, "failed_test": fail_name, "framework_attempts": 2,
    "phases_entered": ["TEST"], "phases_completed": [],
    "FIX_entered": False, "FMT_entered": False, "checks": len(checks),
    "original_archive": pin(archive.read_bytes()), "original_RESULT": pin(result_bytes),
    "scope": "Original failed run remains failed. Original enum/umask not observed. Compiler tool versions recorded; full compiler binary hashes not claimed."}
with (ROOT / "SAVED_ORIGINAL_VALIDATION_REVIEW.json").open("x", encoding="utf-8") as fp:
    json.dump({"summary": summary, "checks": checks}, fp, indent=2, sort_keys=True)
    fp.write("\n")
print(json.dumps(summary, sort_keys=True))
