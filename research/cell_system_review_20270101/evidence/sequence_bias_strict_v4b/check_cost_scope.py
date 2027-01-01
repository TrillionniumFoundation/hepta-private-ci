#!/usr/bin/env python3
"""Audit the complete frozen ledger; do not infer unknown costs as zero."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def read(path: Path):
    return json.loads(path.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    base = args.base
    folder = base / "v4b_checked_quotient"
    raw = (folder / "full_cost_ledger.json").read_bytes()
    ledger = json.loads(raw)
    receipt = read(folder / "evaluation_receipt.json")
    measurements = read(folder / "measurements.json")
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == receipt["full_cost_ledger"]["sha256"]
    assert ledger["schema"] == "hepta.hia.agent.cost-ledger.v1"
    assert ledger["context"] == receipt["context"]
    assert ledger["entries_truncated"] is False
    assert ledger["failed_attempts_retained"] is True
    assert ledger["external_costs_complete"] is False
    assert ledger["full_search_cost_complete"] is False
    assert ledger["net_optimization_benefit_proved"] is False
    assert ledger["external_costs"] == {"discovery_wall_ns": None, "model_tokens": None, "model_wall_ns": None}
    assert ledger["adoption_wall_ns"] is None and ledger["future_execution_count"] == "0"
    rows = ledger["entries"]
    assert all(type(r["sequence"]) is int and r["sequence"] > 0 for r in rows)
    assert len({r["sequence"] for r in rows}) == len(rows)
    assert [r["sequence"] for r in rows] == sorted(r["sequence"] for r in rows)
    assert all(isinstance(r["wall_ns"], str) and r["wall_ns"].isdigit() for r in rows)
    context_id = receipt["context"]["id"]
    current = [r for r in rows if r["context_id"] == context_id]
    unscoped = [r for r in rows if r["context_id"] is None]
    other = [r for r in rows if r["context_id"] not in [None, context_id]]
    assert sum(int(r["wall_ns"]) for r in current) == int(ledger["context_tool_wall_ns_before_evaluation"])
    assert sum(int(r["wall_ns"]) for r in unscoped) == int(ledger["unattributed_discovery_artifact_read_wall_ns"])
    assert len(current) + len(unscoped) + len(other) == len(rows)
    expected_current_ids = {}
    for name in ["import", "core", "emit", "native"]:
        worker = read(base / f"bias4b_{name}_terminal.raw.json")
        expected_current_ids[worker["response"]["request_id"]] = name
    assert {r["request_id"] for r in current} == set(expected_current_ids)
    assert len(current) == 4 and all(r["status"] == "completed" for r in current)
    assert all(r["details"]["error"] is None and r["details"]["replayed"] is False for r in current)
    preparation = []
    for name in ["source", "workload", "context"]:
        worker = read(base / f"bias4b_{name}_terminal.raw.json")
        request_id = worker["response"]["request_id"]
        matches = [r for r in rows if r["request_id"] == request_id]
        assert len(matches) == 1 and matches[0]["context_id"] is None
        assert matches[0]["status"] == "completed" and matches[0]["details"]["replayed"] is False
        preparation.append({"stage": name, "entry": matches[0]})
    evaluation_request_id = read(base / "bias4b_evaluate_terminal.raw.json")["response"]["request_id"]
    evaluation_rows = [r for r in rows if r["request_id"] == evaluation_request_id]
    native_child_wall = sum(int(measurements["native_runs"][side]["normal"]["wall_ns"]) for side in ["baseline", "candidate"])
    assert native_child_wall == int(ledger["native_child_wall_ns"])
    assert native_child_wall <= int(ledger["evaluation_wall_ns_through_report"])
    native_call_wall = sum(int(measurements["native_runs"][side]["total_native_ns"]) for side in ["baseline", "candidate"])
    assert native_call_wall <= native_child_wall
    assert int(measurements["reference_wall_ns"]) <= int(ledger["evaluation_wall_ns_through_report"])

    prep = read(base / "bias4_prepare_terminal.raw.json")
    rename = read(base / "bias4b_prepare_terminal.raw.json")
    assert prep["returncode"] == rename["returncode"] == 0
    assert prep["native_calls_executed"] == rename["native_calls"] == 0
    assert prep["pure_quotient_cost_measured"] is False
    assert prep["stderr"] == rename["stderr"] == ""
    assert hashlib.sha256((base / "prepare_v3_v4.py").read_bytes()).hexdigest() == prep["script_sha256"]
    assert hashlib.sha256((base / "prepare_v4b_symbol.py").read_bytes()).hexdigest() == rename["script_sha256"]
    desktop_manifest = json.loads(rename["stdout"])
    local_manifest = read(folder / "HOST_PREPARATION_MANIFEST.json")
    changed = [k for k in set(local_manifest) | set(desktop_manifest) if local_manifest.get(k) != desktop_manifest.get(k)]
    assert changed == ["rename_validation_and_file_io_wall_ns_decimal"]
    assert desktop_manifest["source_sha256"] == local_manifest["source_sha256"]
    assert desktop_manifest["workload_sha256"] == local_manifest["workload_sha256"]
    report = {
        "schema": "hepta.sequence-bias-cost-scope-review.v1",
        "status": "passed",
        "artifact": receipt["full_cost_ledger"],
        "bytes": len(raw),
        "context": receipt["context"],
        "ledger_scope_verbatim": ledger["scope"],
        "all_entries": len(rows),
        "sequence_min": min(r["sequence"] for r in rows),
        "sequence_max": max(r["sequence"] for r in rows),
        "sequence_gaps_in_retained_prefix": max(r["sequence"] for r in rows) - min(r["sequence"] for r in rows) + 1 - len(rows),
        "retained_prefix_status_counts_not_attributed_to_this_context": dict(Counter(r["status"] for r in rows)),
        "context_entries": current,
        "context_entry_count": len(current),
        "context_tool_wall_ns_before_evaluation": ledger["context_tool_wall_ns_before_evaluation"],
        "unscoped_entry_count": len(unscoped),
        "unscoped_wall_ns_not_all_attributed_to_this_task": ledger["unattributed_discovery_artifact_read_wall_ns"],
        "other_context_entry_count": len(other),
        "other_context_count": len({r["context_id"] for r in other}),
        "known_setup_entries_identified_by_exact_original_request_id": preparation,
        "known_setup_wall_ns_decimal": str(sum(int(r["entry"]["wall_ns"]) for r in preparation)),
        "evaluation_request_id": evaluation_request_id,
        "evaluation_request_rows_in_snapshot": evaluation_rows,
        "evaluation_wall_ns_through_report": ledger["evaluation_wall_ns_through_report"],
        "native_child_wall_ns": ledger["native_child_wall_ns"],
        "native_measured_calls_total_ns_decimal": str(native_call_wall),
        "reference_wall_ns": measurements["reference_wall_ns"],
        "cost_hierarchy_note": "Native call timing is inside native child wall time; native children and reference execution are inside evaluation wall time. These are nested observations, not additive independent costs.",
        "external_cost_source_verbatim": ledger["external_cost_source"],
        "external_costs": ledger["external_costs"],
        "external_costs_complete": ledger["external_costs_complete"],
        "full_search_cost_complete": ledger["full_search_cost_complete"],
        "adoption_wall_ns": ledger["adoption_wall_ns"],
        "future_execution_count": ledger["future_execution_count"],
        "net_optimization_benefit_proved": ledger["net_optimization_benefit_proved"],
        "host_preparation_observations": {
            "preparation_script_sha256": prep["script_sha256"],
            "preparation_plus_oracle_and_file_io_wall_ns_decimal": prep["preparation_plus_oracle_and_file_io_wall_ns_decimal"],
            "rename_script_sha256": rename["script_sha256"],
            "rename_subprocess_wall_ns_decimal": rename["wall_ns_decimal"],
            "rename_inner_validation_and_file_io_wall_ns_decimal": desktop_manifest["rename_validation_and_file_io_wall_ns_decimal"],
            "local_preparation_manifest_timing_is_a_separate_observation": local_manifest["rename_validation_and_file_io_wall_ns_decimal"],
            "pure_quotient_cost_measured": False,
            "native_calls_executed_during_preparation": 0,
        },
        "post_snapshot_readback_cost_fully_included": False,
        "end_to_end_total_cost_or_performance_improvement_claimed": False,
    }
    (base / "COST_SCOPE_REVIEW.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["status", "bytes", "all_entries", "context_entry_count", "context_tool_wall_ns_before_evaluation", "known_setup_wall_ns_decimal", "evaluation_wall_ns_through_report", "native_child_wall_ns", "external_costs_complete", "full_search_cost_complete"]}))


if __name__ == "__main__":
    main()
