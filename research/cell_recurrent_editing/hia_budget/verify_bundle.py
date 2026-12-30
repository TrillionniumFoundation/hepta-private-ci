#!/usr/bin/env python3
"""Read-only integrity and finite-observation checks; does not load native code."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_text())


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def main():
    summary = read("HIA_EVIDENCE_SUMMARY.json")
    for file, key in [("source.core.json", "original_source"), ("evidence/canonical_core.json", "canonical_core"),
                      ("evidence/program.so", "native_image"), ("evidence/candidate.o", "object")]:
        assert digest(file) == summary["identities"][key]["sha256"], file
    assert read("source.core.json") == read("evidence/canonical_core.json")
    assert read("workload.json") == read("workload.compact.json")
    for item in read("SOURCE_FREEZE.json")["files"]:
        assert digest(item["path"]) == item["sha256"], item["path"]
        assert (ROOT / item["path"]).stat().st_size == item["size_bytes"]
    for query in summary["native_verification"]["queries"]:
        assert digest("evidence/queries/" + query["name"]) == query["sha256"]
    evaluation = read("evidence/evaluation_receipt.json")
    assert evaluation["baseline_artifact"] == evaluation["candidate_artifact"]
    assert evaluation["outcome"] == "unchanged"
    assert evaluation["planned_workload_complete"] and evaluation["report_complete"] and evaluation["termination_confirmed"]
    assert evaluation["adopted"] is False and evaluation["net_optimization_benefit_proved"] is False
    cases = read("workload.compact.json")["cases"]
    assert len(cases) == 512
    assert digest("workload.compact.json") == "25a608d568f136f577c19297c6e6568de9620532c114abde56699ce3e1807887"
    expected = []
    for case in cases:
        a, b, c, d = case["arguments"]
        assert all(type(v) is int and 0 <= v < 2**64 for v in (a, b, c, d))
        value = 2 if b == 0 or d == 0 else 3 if max(a, b, c, d) >= 2**32 else int(Fraction(a, b) <= Fraction(c, d))
        assert case["expected"] == {"status": "returned", "values": [value]}
        expected.append(value)
    calls = 0
    for report in read("evidence/native_workload_observations.json")["reports"].values():
        assert report["artifact_sha256"] == summary["identities"]["native_image"]["sha256"]
        assert report["complete"] and report["completed_cases"] == report["measured_calls"] == 512
        observations = report["observations"]
        assert len(observations) == len(expected)
        for actual, want in zip(observations, expected):
            assert actual["status"] == "returned" and actual["mismatch"] is False and actual["values"] == [want]
        calls += report["measured_calls"]
    assert calls == 1024
    bridge = read("evidence/solver_bridge_result.json")
    assert bridge["passed"] and bridge["scenario_count"] == 10 and bridge["native_calls"] == 7
    assert bridge["native_image_sha256"] == summary["identities"]["native_image"]["sha256"]
    assert bridge["stored_edit_verification_still_required"] and bridge["adoption_performed"] is False
    for scenario in bridge["scenarios"]:
        assert scenario["passed"] and scenario["prepared"]["adoption_performed"] is False
        assert "candidate_passed" not in scenario["prepared"]
        if scenario["comparison"] is not None:
            assert scenario["comparison"]["stored_edit_verification_still_required"]
            assert "candidate_passed" not in scenario["comparison"]
    manifest = ROOT / "PUBLICATION_MANIFEST.json"
    if manifest.exists():
        for entry in read("PUBLICATION_MANIFEST.json")["files"]:
            assert not entry["path"].startswith("private/")
            assert digest(entry["path"]) == entry["sha256"], entry["path"]
            assert (ROOT / entry["path"]).stat().st_size == entry["size_bytes"]
    print(json.dumps({"passed": True, "source_artifact_binding_checked": True, "object_image_query_hashes_checked": True,
                      "unique_cases": len(cases), "native_calls_in_retained_evaluation": calls,
                      "status_counts_per_run": dict(Counter(str(x) for x in expected)),
                      "bridge_scenarios": 10, "bridge_native_calls_in_retained_run": 7,
                      "new_native_execution_performed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
