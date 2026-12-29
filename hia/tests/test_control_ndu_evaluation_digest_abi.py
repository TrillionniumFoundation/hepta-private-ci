#!/usr/bin/env python3
"""Complete frozen Rust comparison, original ABI boundaries and actual current callers."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys

from control_ndu_evaluation_digest_cases import (
    Case, DIGEST_FIELDS, LENGTH_VALUES, VECTOR_FIELDS, cases, evaluation, pack_case,
)
from control_ndu_evaluation_digest_protocol import record, split_records
from control_ndu_evaluation_digest_repo import HERE, command, run, track

def execute(spec, work, report):
    original = report["ndu_evaluation_corpus"]
    corpus = spec["contract"]["corpus"]
    for key in ("case_count","vector_id_occurrences","maximum_vector_id_counts","all_stable_id_occurrences","maximum_id_bytes","evaluation_input_bytes","evaluation_input_sha256","length_projection_values","length_projection_input_sha256"):
        assert original[key] == corpus[key], key
    rows = cases()
    digests = split_records(spec["expected"].read_bytes())
    assert len(rows) == len(digests) == 2261 and all(len(value) == 32 for value in digests)
    stream_frames = sum(4 + sum(len(getattr(case.evaluation, field)) for field in VECTOR_FIELDS)
                        for case in rows)
    report.update(whole_object_cases=len(rows), typed_cases=len(rows),
                  raw_frame_cases=stream_frames,
                  scalar_length_projections=len(LENGTH_VALUES),
                  length_projection_is_not_huge_object_execution=True,
                  original_rust_oracle_executed=True,
                  complete_original_result_bytes=spec["expected"].stat().st_size,
                  complete_original_result_sha256=hashlib.sha256(spec["expected"].read_bytes()).hexdigest(),
                  corpus=corpus)
    all_digests = bytes(range(96))
    value = replace(evaluation(), body_generation=1,
                    **{field: all_digests[index * 32:index * 32 + 32]
                       for index, field in enumerate(DIGEST_FIELDS[:3])},
                    evaluated_candidate_ids=(b"A", b"A"),
                    rejected_candidate_ids=(b"B",), pareto_candidate_ids=(),
                    advisory_candidate_id=b"R", uncertainty_digest=bytes(range(32)),
                    disposition=4)
    boundary_case = Case("boundary-evaluation", value)
    auxiliary = work / "original-boundary-input.bin"
    auxiliary.write_bytes(record(pack_case(boundary_case)))
    track(report, auxiliary)
    outputs = {}
    for name, profile in report["original_profiles"].items():
        output = command([profile["binary"]["path"], "evaluation"], work,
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
    command([sys.executable, "-B", HERE / "control_ndu_evaluation_digest_native_probe.py",
             "--native-dir", spec["native"], "--original-work", work / "originals",
             "--output", original_output], work, "original-native-streams",
            report, spec["env"], 60)
    command([sys.executable, "-B", HERE / "control_digest_stream_boundary_probe.py",
             "--module", "control_ndu_evaluation_digest", "--native-dir", spec["native"],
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
    assert len(original_native["symbols"]) == 2
    assert all(row["whole_original_cases"] == len(rows)
               for row in original_native["symbols"])
    report.update(native_reports=native_reports, native_exports=original_native["symbols"],
                  native_calls=groups, native_call_total=attempted,
                  verified_native_calls=verified, raw_abi_passed=True)
    report["original_scope"] = (
        "2261 complete NduPlanEvaluationV1 objects, all 12 fields, independent three-vector order and duplicates, all five dispositions, Some/None advisory, full u64 generation and unbounded streamed vectors. Complete expected digests come only from both frozen Rust profiles. "
        "The original two-export full-stream probe retains its 60-second budget; "
        "original ABI boundary and concurrent cases run in a separately bounded 60-second stage. "
        "Fifteen full-usize count observations are scalar projections, not huge-object execution. "
        "The auxiliary boundary object's expected result also comes from both original Rust "
        "profiles and is not added to the frozen corpus. Every malformed, short and over-capacity "
        "call preserves every buffer and red zone. Current default/native checked/optimized "
        "callers and actual-output corruption tests are separate required stages.")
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
