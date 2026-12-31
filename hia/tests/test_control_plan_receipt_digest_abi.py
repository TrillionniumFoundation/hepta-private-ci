#!/usr/bin/env python3
"""Complete original Receipt objects, ABI boundaries and actual current callers."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

from control_plan_receipt_digest_cases import (
    BEGIN_DIGEST_FIELDS, FINISH_DIGEST_FIELDS, LENGTH_VALUES, Case,
    cases, pack_case, receipt,
)
from control_plan_receipt_digest_protocol import record, split_records
from control_plan_receipt_digest_repo import HERE, command, run, track

def execute(spec, work, report):
    original = report["receipt_corpus"]
    corpus = spec["contract"]["corpus"]
    for key in ("case_count", "rejected_id_occurrences", "maximum_rejected_id_count",
                "all_stable_id_occurrences", "chosen_id_some_cases", "chosen_digest_some_cases",
                "maximum_id_bytes", "receipt_input_bytes", "receipt_input_sha256",
                "length_projection_values", "length_projection_input_sha256"):
        assert original[key] == corpus[key], key
    rows = cases()
    digests = split_records(spec["expected"].read_bytes())
    assert len(rows) == len(digests) == 2400 and all(len(value) == 32 for value in digests)
    stream_frames = sum(2 + len(case.receipt.resource_rejected_candidate_ids) for case in rows)
    assert stream_frames == 83670
    assert sum(len(case.receipt.resource_rejected_candidate_ids) for case in rows) == 78870
    report.update(whole_object_cases=len(rows), typed_cases=len(rows),
                  raw_frame_cases=stream_frames,
                  scalar_length_projections=len(LENGTH_VALUES),
                  length_projection_is_not_huge_object_execution=True,
                  original_rust_oracle_executed=True,
                  complete_original_result_bytes=spec["expected"].stat().st_size,
                  complete_original_result_sha256=hashlib.sha256(spec["expected"].read_bytes()).hexdigest(),
                  corpus=corpus)
    begin_digests = bytes(range(256))
    finish_digests = bytes(range(128))
    value = replace(receipt(), plan_id=b"P", body_generation=1,
                    **{field: begin_digests[index * 32:index * 32 + 32]
                       for index, field in enumerate(BEGIN_DIGEST_FIELDS)},
                    **{field: finish_digests[index * 32:index * 32 + 32]
                       for index, field in enumerate(FINISH_DIGEST_FIELDS)},
                    resource_rejected_candidate_ids=(b"A", b"A"),
                    expires_at_micros=(1 << 64) - 1, evaluation_disposition=4,
                    search_disclosure=3, chosen_candidate_id=b"C",
                    chosen_plan_digest=bytes(range(32)))
    boundary_case = Case("boundary-receipt", value)
    auxiliary = work / "original-boundary-input.bin"
    auxiliary.write_bytes(record(pack_case(boundary_case)))
    track(report, auxiliary)
    outputs = {}
    for name, profile in report["original_profiles"].items():
        output = command([profile["binary"]["path"], "receipt"], work,
                         "original-boundary-" + name, report, spec["env"], 60,
                         stdin=auxiliary)
        track(report, output)
        values = split_records(output.read_bytes())
        assert len(values) == 1 and len(values[0]) == 32
        outputs[name] = output
    assert outputs["checked"].read_bytes() == outputs["optimized"].read_bytes()
    report.update(auxiliary_original_boundary_objects=1,
                  auxiliary_boundary_original_profiles_equal=True,
                  auxiliary_boundary_not_added_to_original_corpus=True)
    original_output = work / "native-original-streams"
    boundary_output = work / "native-boundaries"
    command([sys.executable, "-B", HERE / "control_plan_receipt_digest_native_probe.py",
             "--native-dir", spec["native"], "--original-work", work / "originals",
             "--output", original_output], work, "original-native-streams",
            report, spec["env"], 60)
    command([sys.executable, "-B", HERE / "control_digest_stream_boundary_probe.py",
             "--module", "control_plan_receipt_digest", "--native-dir", spec["native"],
             "--original-work", work / "originals", "--expected-boundary", outputs["checked"],
             "--output", boundary_output], work, "original-native-boundaries",
            report, spec["env"], 60)
    native_reports = []
    groups = {}
    attempted = verified = 0
    for directory in (original_output, boundary_output):
        path = directory / "report.json"
        value = json.loads(path.read_bytes())
        assert value["passed"] is True
        assert value["verified_native_calls"] == value["native_attempts"]
        attempted += value["native_attempts"]
        verified += value["verified_native_calls"]
        native_reports.append(track(report, path))
        for name, count in value["groups"].items():
            groups[name] = groups.get(name, 0) + count
        for row in value["evidence"].values():
            actual = track(report, Path(row["path"]))
            assert actual["bytes"] == row["bytes"] and actual["sha256"] == row["sha256"]
    original_native = json.loads((original_output / "report.json").read_bytes())
    assert original_native["verified_native_calls"] == 167370
    assert len(original_native["symbols"]) == 2
    assert all(row["whole_original_cases"] == len(rows)
               for row in original_native["symbols"])
    report.update(native_reports=native_reports, native_exports=original_native["symbols"],
                  native_calls=groups, native_call_total=attempted,
                  verified_native_calls=verified, raw_abi_passed=True)
    report["original_scope"] = (
        "2400 complete FeasiblePlanReceiptV1 objects and all 22 fields, original rejection "
        "order and duplicates, independent optional ID/digest including Some(ZERO), all "
        "five evaluation/four search tags, nonzero full-u64 generation and full-u64 expiry. "
        "Complete expected digests come only from both frozen Rust profiles. Original "
        "two-export whole streams retain their 60-second budget and 167370 calls, including "
        "15 separate scalar count observations per export, which are not huge-object execution. "
        "All original short/malformed/over-capacity boundary assertions are retained. The "
        "single auxiliary boundary receipt is executed by both original Rust profiles, "
        "without changing the frozen corpus. The shared boundary/concurrency stage retains "
        "its own original 60-second budget and four workers/32 original cases per export. "
        "Current default/native checked/optimized callers and actual-output corruption "
        "tests remain separate required stages. No external workspace authentication is claimed.")
    assert spec["expected"].read_bytes() == b"".join(record(value) for value in digests)
    return rows, digests

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--require-sha2-custody", action="store_true")
    run(parser.parse_args(), execute)

if __name__ == "__main__":
    main()
