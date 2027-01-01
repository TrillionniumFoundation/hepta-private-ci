"""Verify retained data only. No Rust runner, model, provider, or cache writes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zlib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def parse_tool(value):
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return json.loads("\n".join(
        item["text"] for item in value["content"] if item["type"] == "text"
    ))


def source_rows(value):
    rows = {row["path"]: row for row in value["files"]}
    assert len(rows) == len(value["files"])
    for row in rows.values():
        data = row["content"].encode()
        identity = row.get("candidate", row)
        assert len(data) == identity["bytes"]
        assert sha(data) == identity["sha256"]
        assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == identity["git_blob"]
    return rows


def review_junit(directory, label, expected, filtered):
    data = (directory / (label + ".junit.xml")).read_bytes()
    root = ET.fromstring(data)
    cases = root.findall(".//testcase")
    names = [case.attrib["classname"] + "::" + case.attrib["name"] for case in cases]
    assert sorted(names) == sorted(expected) and len(set(names)) == len(expected)
    for node in ("failure", "error", "skipped"):
        assert not root.findall(".//" + node)
    assert int(root.attrib["tests"]) == len(expected)
    for key in ("failures", "errors", "skipped"):
        assert int(root.attrib[key]) == 0
    verification = read_json(directory / (label + ".verification.json"))
    assert verification["junit_sha256"] == sha(data)
    assert verification["junit_bytes"] == len(data)
    assert verification["retry_count"] == 0
    assert sorted(verification["test_names"]) == sorted(expected)
    stderr = (directory / (label + ".stderr.log")).read_text()
    pattern = rf"Summary .*\b{len(expected)} tests? run:\s*{len(expected)} passed, {filtered} skipped"
    assert re.search(pattern, stderr)
    return {
        "test_names": names,
        "executed": len(cases),
        "passed": len(cases),
        "failed": 0,
        "junit_skip_elements": 0,
        "other_cases_filtered_by_explicit_target_selection": filtered,
        "nextest_seconds": float(root.attrib["time"]),
        "case_seconds": {name: float(case.attrib["time"]) for name, case in zip(names, cases, strict=True)},
        "junit_bytes": len(data),
        "junit_sha256": sha(data),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--process-status", type=Path, required=True)
    parser.add_argument("--process-streams", type=Path, required=True)
    parser.add_argument("--custody-manifest", type=Path, required=True)
    parser.add_argument("--custody-result", type=Path, required=True)
    parser.add_argument("--original59", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    directory = args.evidence
    custody = read_json(args.custody_manifest)
    assert len(custody["source_files"]) == 128
    for name, identity in custody["source_files"].items():
        assert Path(name).name == name
        data = (directory / name).read_bytes()
        assert len(data) == identity["bytes"] and sha(data) == identity["sha256"]
    assert "FAILURE.json" not in custody["source_files"]
    assert not (directory / "FAILURE.json").exists()
    custody_result = read_json(args.custody_result)
    assert custody_result["failure_absent_before_and_after"] is True
    assert custody_result["source_metadata_and_bytes_unchanged"] is True
    assert custody_result["rust_model_provider_executions"] == 0

    status = parse_tool(read_json(args.process_status))
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    for field in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        assert status[field] is True
    for field in ("automatic_retry", "cancelled", "timed_out"):
        assert status[field] is False
    streams = parse_tool(read_json(args.process_streams))
    for name in ("stdout", "stderr"):
        stream = streams[name]
        assert stream["offset"] == 0 and stream["eof"] is True
        assert stream["size"] == stream["next_offset"] == len(stream["text"].encode())
        assert bytes.fromhex(stream["bytes_hex"]) == stream["text"].encode()
    assert streams["stderr"]["size"] == 0
    final_print = json.loads(streams["stdout"]["text"])
    assert final_print["accepted"] is True and final_print["outer_intended_exit_code"] == 0

    terminal = read_json(directory / "OUTER_TERMINAL.json")
    result = read_json(directory / "RESULT.json")
    protocol = read_json(directory / "PROTOCOL_TARGETED_3P2_R1.json")
    assert terminal["accepted"] is True and terminal["outer_intended_exit_code"] == 0
    assert terminal["final_matches_tested_input"] is True
    assert terminal.get("original_cache_after_error") is None
    assert len(terminal["phases"]) == 22
    for phase in terminal["phases"]:
        assert phase["exit_code"] == 0 and phase["output_complete"] is True
        assert phase["child_group_cleanup"]["termination_confirmed"] is True
        assert read_json(directory / (phase["label"] + ".receipt.json")) == phase
        for name in ("stdout", "stderr"):
            data = (directory / (phase["label"] + "." + name + ".log")).read_bytes()
            assert len(data) == phase[name]["bytes"] and sha(data) == phase[name]["sha256"]

    frozen = source_rows(read_json(directory / "SOURCE_FROZEN_TARGETED_3P2_R1.json"))
    tested = source_rows(read_json(directory / "TESTED_SOURCE_CAPSULE.json"))
    final = source_rows(read_json(directory / "FINAL_SOURCE_CAPSULE.json"))
    original59 = source_rows(read_json(args.original59))
    assert len(frozen) == len(tested) == len(final) == 60 and len(original59) == 59
    assert frozen.keys() == tested.keys() == final.keys()
    for path in frozen:
        assert frozen[path]["content"] == tested[path]["content"] == final[path]["content"]
        assert final[path]["tested_sha256"] == tested[path]["sha256"]
    for path in original59:
        assert original59[path]["content"] == frozen[path]["content"]
    fixture = "codex-rs/hepta-agentd/src/shared_terminal_runtime_test_support.rs"
    assert frozen.keys() - original59.keys() == {fixture}
    assert frozen[fixture]["candidate"]["git_blob"] == "9ab7a04af702f7bc916ac0b9d4eab8d73d079058"
    assert frozen[fixture]["before"]["git_blob"] == "dc82b933962d928295bc4d6f5578c19bed131aae"

    cache = read_json(directory / "CACHE_COPY_RECEIPT.json")
    assert cache["accepted_independent_copy"] is True
    for key in ("original_stat_manifest", "selected_content_manifest"):
        entry = cache[key]
        compressed = (directory / entry["file"]).read_bytes()
        assert len(compressed) == entry["stored_bytes"] and sha(compressed) == entry["stored_sha256"]
        decoder = zlib.decompressobj()
        expanded = decoder.decompress(compressed, entry["uncompressed_bytes"] + 1)
        assert decoder.eof and not decoder.unconsumed_tail and not decoder.unused_data
        assert len(expanded) == entry["uncompressed_bytes"] and sha(expanded) == entry["uncompressed_sha256"]
    cache_after = terminal["original_cache_after"]
    assert cache_after["all_original_metadata_unchanged"] is True
    assert cache_after["selected_original_bytes_unchanged"] is True
    assert cache_after["unselected_original_byte_hashes_verified"] is False
    assert cache_after["original_stat_sha256"] == cache["original_stat_manifest"]["uncompressed_sha256"]
    assert cache_after["selected_content_sha256"] == cache["selected_content_manifest"]["uncompressed_sha256"]
    assert sum(item["regular_files_with_distinct_inodes"] for item in cache["copy_phases"]) == 91846

    lib = review_junit(directory, "lib_test", protocol["mandatory_lib_tests"], 340)
    capture = review_junit(directory, "capture_test", protocol["mandatory_integration_tests"], 0)
    assert lib["executed"] == 3 and capture["executed"] == 2
    assert result["lib_tests"] == 3 and result["capture_tests"] == 2
    assert result["retry_count"] == 0 and result["full797_gate_passed_claim"] is False
    for name, field in (("codex", "source_built_codex"), ("hepta-infer-worker", "source_built_worker")):
        for key in ("bytes", "sha256", "source_inventory_sha256"):
            assert result[field][key] == protocol["origin_r3"]["binaries"][name][key]
            assert terminal[field][key] == result[field][key]

    public = {
        "schema": "hepta.native-readiness.targeted-3p2.public-result.r1.v1",
        "status": "passed_with_completed_original_evidence_custody",
        "outer_exit_code": 0,
        "automatic_retry": False,
        "test_retries": 0,
        "source_scope": {
            "reference_commit": "57a18477555f9479b32fd0eb1790f26ef8d31386",
            "frozen_candidate_count": 60,
            "original_59_sources_byte_identical": True,
            "only_additional_fixture": fixture,
            "fixture_before": frozen[fixture]["before"],
            "fixture_candidate": frozen[fixture]["candidate"],
            "tested_source_inventory_sha256": result["tested_source_inventory_sha256"],
            "tested_and_final_all_contents_identical": True,
            "current_main64_included": False,
            "new_physical_consumer_included": False,
        },
        "tests": {"three_original_library_failures": lib, "two_complete_capture_targets": capture},
        "timing_seconds": {
            "before_terminal_custody": terminal["elapsed_seconds_before_terminal_custody"],
            "before_result_custody": result["elapsed_seconds_before_result_custody"],
            "after_custody_stdout": final_print["elapsed_seconds"],
        },
        "production_binaries": {name: result[field] for name, field in
            (("codex", "source_built_codex"), ("hepta-infer-worker", "source_built_worker"))},
        "cache": {
            "source": "original R3 target, not the rejected original R1 cache",
            "selected_subtrees": cache["selected_subtrees"],
            "independent_regular_file_inodes": 91846,
            "selected_logical_bytes": cache["selected"]["logical_bytes"],
            "original_metadata_and_selected_content_unchanged_during_gate": True,
            "unselected_original_byte_hashes_verified": False,
            "original_stat_sha256": cache_after["original_stat_sha256"],
            "selected_content_sha256": cache_after["selected_content_sha256"],
        },
        "custody": {
            "original_files": 128,
            "all_original_file_hashes_verified": True,
            "all_22_phase_receipts_and_full_streams_verified": True,
            "failure_absent_in_complete_remote_before_and_after_inventory": True,
            "private_archive_bytes": custody_result["zip_bytes"],
            "private_archive_sha256": custody_result["zip_sha256"],
            "custody_manifest_sha256": custody_result["manifest_sha256"],
            "review_script_sha256": sha(Path(__file__).read_bytes()),
            "result_sha256": sha((directory / "RESULT.json").read_bytes()),
            "outer_terminal_sha256": sha((directory / "OUTER_TERMINAL.json").read_bytes()),
        },
        "qualification_limits": {
            "original_R3_797_case_result_retained": {"passed": 794, "failed": 3, "original_ignored_measurements_not_run": 2},
            "original_R3_secondary_cache_custody_failure_retained": True,
            "combined_797_case_green_claim": False,
            "current_main64_qualification_claim": False,
            "new_physical_consumer_qualification_claim": False,
            "new_scientific_model_or_provider_experiments": 0,
            "ordinary_fixture_mock_responses_are_not_scientific_model_results": True,
            "performance_improvement_claim": False,
        },
    }
    encoded = json.dumps(public, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    for private_fragment in ("/Users/", "/home/", "job_id", "launch_nonce", "ssh_target", "idempotency_key"):
        assert private_fragment not in encoded
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(encoded)
    print(json.dumps({"public_result_bytes": len(encoded.encode()), "public_result_sha256": sha(encoded.encode()), "stored_data_checks_only": True, "new_Rust_model_provider_executions": 0}))


if __name__ == "__main__":
    main()
