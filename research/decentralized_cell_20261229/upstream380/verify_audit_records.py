"""Verify retained source/log identities; do not rerun Rust or scientific studies."""
from pathlib import Path
import gzip
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def compare_sources(label, manifest):
    rows = []
    for path, expected in manifest.items():
        expected_sha = expected["sha256"] if isinstance(expected, dict) else expected
        actual = sha((SRC / path).read_bytes())
        rows.append({"path": path, "actual_sha256": actual,
                     "expected_sha256": expected_sha, "identical": actual == expected_sha})
    return {"label": label, "count": len(rows),
            "identical_count": sum(row["identical"] for row in rows), "files": rows}


def main():
    retrieved = read_json(ROOT / "UPSTREAM_RETRIEVAL.json")
    identities = []
    for item in retrieved["retrieved"]:
        raw = (SRC / item["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == item["git_blob"], item["path"]
        identities.append({"path": item["path"], "git_blob": blob,
                           "sha256": sha(raw), "bytes": len(raw)})
    cell = SRC / "research/cell_system_review_20261229"
    typed_before = read_json(cell / "typed_integration/TESTED_SOURCE_BEFORE.json")
    typed_final = read_json(cell / "typed_integration/FINAL_SOURCE.json")
    phase_a_before = read_json(cell / "validation/TESTED_SOURCE_BEFORE.json")
    phase_a_final = read_json(cell / "validation/RUST_FIX_FMT.json")["final_sources"]
    comparisons = [
        compare_sources("typed_final_to_head", typed_final),
        compare_sources("typed_test_before_to_head", typed_before["files"]),
        compare_sources("phase_a_final_to_head", phase_a_final),
        compare_sources("phase_a_test_before_to_head", phase_a_before["files"]),
        compare_sources("phase_a_consumed_by_typed_to_head", typed_before["phase_a_final_sources"]),
    ]
    assert [x["identical_count"] for x in comparisons] == [25, 24, 12, 11, 12]
    source_set = "".join(path + "\0" + sha((SRC / path).read_bytes()) + "\n"
                         for path in sorted(typed_final))
    assert sha(source_set.encode()) == "5c6155de47c6d442316755b6a75a1760670e3b943a08dcf3e6d7fe33e6a98b28"
    # Only this exact formatting rewrite is reconstructed. The ledger test's
    # formatting/clone change remains attributed to its retained author receipt.
    journal = (SRC / "codex-rs/hepta-neuron/src/cell_journal.rs").read_text()
    before = journal.replace(
        "fn header<K: CellKernelV1>(\n    specs: &[CellJournalPartitionV1<K>],\n) -> Result<Vec<u8>, CellExecutionError> {",
        "fn header<K: CellKernelV1>(specs: &[CellJournalPartitionV1<K>]) -> Result<Vec<u8>, CellExecutionError> {",
    )
    assert sha(before.encode()) == typed_before["files"]["codex-rs/hepta-neuron/src/cell_journal.rs"]["sha256"]
    log_checks = []
    for directory, metadata, streams in [
        ("typed_integration", "TEST_RESULT.json", ("stdout", "stderr")),
        ("validation", "RUST_TEST_PASSED.json", ("stdout", "stderr")),
        ("validation", "RUST_TEST_INITIAL.json", ("stderr",)),
    ]:
        receipt = read_json(cell / directory / metadata)
        for stream in streams:
            record = receipt.get("streams", receipt.get("logs"))[stream]
            name = record.get("gzip_path", record.get("file"))
            packed = (cell / directory / name).read_bytes()
            plain = gzip.decompress(packed)
            assert sha(packed) == record.get("gzip_sha256", record.get("compressed_sha256"))
            assert sha(plain) == record["published_sha256"]
            assert len(plain) == record["published_bytes"]
            text = plain.decode()
            summaries = re.findall(r"Summary[^\n]+", text)
            log_checks.append({"path": str((cell / directory / name).relative_to(SRC)),
                               "gzip_sha256": sha(packed), "published_sha256": sha(plain),
                               "published_bytes": len(plain), "summaries": summaries,
                               "passing_test_lines": len(re.findall(r"^\s*PASS ", text, re.M)),
                               "failing_test_lines": len(re.findall(r"^\s*FAIL ", text, re.M))})
    ci = ROOT / "ci-observation"
    archive = (ci / "hcsn-numerical-results-1466940.zip").read_bytes()
    assert sha(archive) == "ac14e3ae33078417e0ad0b741504972a5fc7280449af1f06d31999246a03fac0"
    summary = read_json(ci / "artifact/SUMMARY.json")
    ci_sources = []
    for path, expected in summary["source_sha256"].items():
        local = SRC / path
        if local.exists():
            actual = sha(local.read_bytes())
            assert actual == expected, path
            ci_sources.append({"path": path, "ci_sha256": expected, "current_head_sha256": actual})
    theta = read_json(ci / "artifact/theta_memory.json")
    assert (theta["checked"], theta["passed"]) == (42, 39)
    failed = [x for x in theta["checks"] if not x["passed"]]
    assert len(failed) == 3
    assert all(x["independent_materialized_drift"] == 0 and not x["rejection"] for x in failed)
    sel = SRC / "tools/hcsn/theta_edit_selection_20261229"
    selected = read_json(sel / "RESULTS.local.json")
    locked = sha((sel / "SELECTION.lock.json").read_bytes())
    assert locked == read_json(sel / "SELECTION.seal.json")["selection_sha256"] == selected["selection_sha256"]
    assert sha((sel / "PROTOCOL.json").read_bytes()) == selected["protocol_sha256"]
    # Small exact-integer arithmetic review, not execution of the Rust kernel.
    tau = 86_400_000_000
    drive = 1 << 24
    assert drive < tau + 1
    assert (tau * 0 + drive) // (tau + 1) == 0
    assert (0 + 1) // 2 == 0 and (1 + 1) // 2 == 1
    result = {
        "schema": "hepta.current-upstream.audit-record-verification.v1",
        "scope": "Source identities, retained old logs, newly collected existing CI artifact, and exact integer counterexamples only.",
        "fixed": retrieved["fixed"],
        "compare": {k: retrieved["compare"][k] for k in ("total_commits", "ahead_by", "behind_by", "too_large")},
        "changed_paths": len(retrieved["compare"]["files"]),
        "retrieved_blob_count": len(identities), "source_identities": identities,
        "source_comparisons": comparisons,
        "typed_header_before_hash_reproduced": True,
        "typed_final_source_set_sha256": sha(source_set.encode()),
        "old_log_identity_checks": log_checks,
        "ci_artifact_sha256": sha(archive), "ci_artifact_bytes": len(archive),
        "ci_source_matches_current_head": ci_sources,
        "ci_sections": {k: {a: b for a, b in v.items() if a != "result"} for k, v in summary["sections"].items()},
        "ci_theta_failed_checks": failed,
        "ci_all_sections_passed": summary["all_sections_passed"],
        "selection_lock_sha256_verified": locked,
        "temporal_v1_counterexample": {"tau_micros": tau, "dt_micros": 1, "prior_q24": 0, "drive_q24": drive, "next_q24": 0,
                                        "smaller_same_input_fixed_points": [0, 1], "small_tau": 1, "small_drive": 1},
        "new_rust_tests_executed": 0, "new_scientific_studies_executed": 0,
        "new_hia_executions": 0, "all_identity_checks_passed": True,
    }
    (ROOT / "AUDIT_RECORD_VERIFICATION.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"retrieved_blobs_verified": len(identities), "changed_paths": result["changed_paths"],
                      "retained_log_streams_verified": len(log_checks), "ci_source_files_matched": len(ci_sources),
                      "existing_ci_theta": {"passed": theta["passed"], "checked": theta["checked"]},
                      "identity_checks_passed": True}))


if __name__ == "__main__":
    main()
