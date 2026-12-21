#!/usr/bin/env python3
"""Read and verify retained combined-workspace evidence; execute no Rust or native code."""
import argparse
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCE_ZIP_SHA = "f7147bea21a5576a7b0ac8e165ab683d08c3486033e8834df00460b3953e0097"
MANIFEST_SHA = "e04cad1107cb1f46c68875cd95e44af73014779fb90f8444868b5d5117cca2d2"
ENTRYPOINT_SHA = "8b9853474e919e73c2aceca2065d4ad1b0094efac82b9b8cf0b106ad17a2d2ca"
RESULT_SHA = "5f7003612a0964e5e2f3ed93544800a1d24711c449287bfc9d8005af625e313f"
SUMMARY_SHA = "e68e3e430a04a398ccb1904afd81ad51af617264256ac32a7f780d3f94d62820"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pin(data):
    return {"bytes": len(data), "sha256": sha(data)}

def verify(root):
    def read(rel):
        p = root / rel
        assert p.is_file() and not p.is_symlink(), rel
        return p.read_bytes()

    source_zip = read("combined_sources.zip")
    manifest_bytes = read("REPLAY_MANIFEST.json")
    assert sha(source_zip) == SOURCE_ZIP_SHA and len(source_zip) == 1437417
    assert sha(manifest_bytes) == MANIFEST_SHA
    assert sha(read("REPLAY_FRESH.py")) == ENTRYPOINT_SHA
    manifest = json.loads(manifest_bytes)
    assert manifest["entrypoint_sha256"] == ENTRYPOINT_SHA
    assert len(manifest["scope"]["packages"]) == 7
    assert manifest["scope"]["full_monorepo_qualification"] is False
    assert manifest["scope"]["new_learning_efficacy_experiment"] is False
    with zipfile.ZipFile(root / "combined_sources.zip") as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == 474
        assert set(names) == set(manifest["files"]) | {"REPLAY_MANIFEST.json"}
        assert archive.read("REPLAY_MANIFEST.json") == manifest_bytes
        for name, expected in manifest["files"].items():
            actual = archive.read(name)
            assert pin(actual) == {"bytes": expected["bytes"], "sha256": expected["sha256"]}, name
        source_bytes = sum(x["bytes"] for x in manifest["files"].values())
        lock_sha = sha(archive.read("codex-rs/Cargo.lock"))
    assert len(manifest["files"]) == 473 and source_bytes == 5198545
    assert lock_sha == "e5fe43af431b526718f5ec24a72b1ce9b4b176fae8dbfc12021970857dcd37fa"
    result_bytes = read("fresh_run1/replay_evidence/REPLAY_RESULT.json")
    assert sha(result_bytes) == RESULT_SHA
    result = json.loads(result_bytes)
    assert result["bundle_sha256"] == SOURCE_ZIP_SHA
    assert result["manifest_sha256"] == MANIFEST_SHA
    assert result["exit_code"] == 0 and result["source_changes"] == []
    assert result["source_files"] == 473 and result["all_requested_gates_executed"] is True
    assert result["tool_version_mismatches"] == []
    assert result["scope"] == manifest["scope"]
    assert result["fixture_environment"] == manifest["fixture_environment"]
    for tool, prefix in manifest["expected_tool_version_prefixes"].items():
        observed = result["tool_versions"][tool]
        assert observed["exit_code"] == 0 and observed["stdout"].startswith(prefix), tool
    commands = result["commands"]
    assert [x["command"] for x in commands] == manifest["test_commands"]
    assert len(commands) == 2 and all(x["exit_code"] == 0 and x["launch_error"] is None for x in commands)
    retained_root = root / "fresh_run1/replay_evidence/retained"
    retained = {str(p.relative_to(retained_root)): pin(p.read_bytes())
                for p in sorted(retained_root.rglob("*")) if p.is_file()}
    assert len(retained) == 404 and sum(x["bytes"] for x in retained.values()) == 762687
    assert commands[0]["retained_fixtures_before"] == {}
    assert (retained == commands[0]["retained_fixtures_after"]
            == commands[1]["retained_fixtures_before"] == commands[1]["retained_fixtures_after"])
    junit_counts = []
    for index, command in enumerate(commands):
        observations = command["junit_observations"]
        assert len(observations) == 1
        observation = observations[0]
        data = read("fresh_run1/replay_evidence/" + observation["saved"])
        assert pin(data) == {"bytes": observation["bytes"], "sha256": observation["sha256"]}
        xml = ET.fromstring(data)
        cases = list(xml.iter("testcase"))
        counts = {"testcases": len(cases), "failures": len(list(xml.iter("failure"))),
                  "errors": len(list(xml.iter("error"))), "skipped": len(list(xml.iter("skipped")))}
        assert counts == {"testcases": [774, 1][index], "failures": 0, "errors": 0, "skipped": 0}
        junit_counts.append(counts)
        stderr = read(f"fresh_run1/replay_evidence/{index:02d}.stderr.txt").decode()
        expected = ["774 tests run: 774 passed, 6 skipped", "1 test run: 1 passed, 13 skipped"][index]
        assert expected in stderr
    summary_bytes = read("COMBINED_GATE_SUMMARY.json")
    assert sha(summary_bytes) == SUMMARY_SHA
    summary = json.loads(summary_bytes)
    assert summary["replay_result_sha256"] == RESULT_SHA
    for key in ["exit_code", "source_files", "source_changes", "all_requested_gates_executed",
                "tool_version_mismatches", "tool_versions"]:
        assert summary[key] == result[key], key
    for index, (abridged, original) in enumerate(zip(summary["commands"], commands)):
        for key in ["command", "exit_code", "launch_error", "wall_nanos", "junit_observations"]:
            assert abridged[key] == original[key], key
        assert abridged["retained_before_count"] == [0, 404][index]
        assert abridged["retained_after_count"] == 404
    driver = json.loads(read("FRESH_RUN_DRIVER.json"))
    assert driver["exit_code"] == 0 and driver["wall_nanos"] == 64017531061
    assert driver["entrypoint_sha256"] == ENTRYPOINT_SHA
    dependency = json.loads(read("prepared/preparation_evidence/DEPENDENCY_CORRECTION_RESULT.json"))
    assert dependency["exit_code"] == 0 and dependency["fixture_packages"] == 50
    assert dependency["original_source_mismatches"] == dependency["dependency_mismatches"] == []
    assert dependency["fixture_lock_sha256"] == lock_sha
    retained_manifest = (json.dumps(retained, sort_keys=True, separators=(",", ":")) + "\n").encode()
    return {"schema": "hepta.combined-delivery-readonly-verification.v1", "status": "PASS",
            "source_zip": pin(source_zip), "manifest_sha256": MANIFEST_SHA,
            "entrypoint_sha256": ENTRYPOINT_SHA, "source_payloads_verified": 473,
            "source_bytes": source_bytes, "replay_result_sha256": RESULT_SHA,
            "junit_counts": junit_counts, "retained_files_verified": len(retained),
            "retained_bytes": sum(x["bytes"] for x in retained.values()),
            "retained_manifest_sha256": sha(retained_manifest), "cold_read_retained_unchanged": True,
            "dependency_record_lock_sha256": lock_sha, "dependency_record_packages": 50,
            "driver_wall_nanos": driver["wall_nanos"],
            "command_wall_nanos": [x["wall_nanos"] for x in commands],
            "new_test_calls": 0, "new_native_calls": 0, "fix_or_fmt_calls": 0,
            "scope": manifest["scope"]}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(verify(args.root), ensure_ascii=False, indent=2))
