"""Whitelisted aggregate projection of private read-only source observations."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def utc(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat() if ms is not None else None


def main(private, output):
    inputs = {}

    def read(name):
        raw = (private/name).read_bytes()
        inputs[name] = {"sha256": sha(raw), "bytes": len(raw)}
        return json.loads(raw)

    inv = read("fresh_inventory.json")
    runtime = read("fresh_runtime.json")
    dep = read("fresh_dependency.json")
    clock = read("fresh_clock.json")
    release = read("fresh_release.json")
    cache_clock = read("fresh_cache_clock.json")
    health = read("fresh_source/admission_2_status.json")
    old_http = read("fresh_input_observation.json")
    original_cfg = read("fresh_source/admission_1_3c84d73798023a82dd5957730d17ca1c62757581de9411bd0e777dfc3bb694fa.json")
    observations = [q for group in inv["recent_failures"] for q in group["last_failures"]]
    observed_diags = [q["data"]["tool_diagnostic"] for q in observations if "tool_diagnostic" in q["data"]]
    diag_serialized = {json.dumps(d, sort_keys=True) for d in observed_diags}
    assert len(diag_serialized) == 1
    diagnostic = json.loads(next(iter(diag_serialized)))
    data = inv["feed_status"]["value"]["data_health"]
    collector = data["collector_progress"]
    feed = {
        "at_ms": inv["feed_status"]["value"]["at_ms"],
        "at_utc": utc(inv["feed_status"]["value"]["at_ms"]),
        "status_sha256": inv["feed_status"]["sha256"],
        "process_state": inv["feed_status"]["value"]["process_state"],
        "data_state": data["data_state"], "quote_fresh_now": data["quote_fresh_now"],
        "counts": collector["counts"], "failure_reasons": collector["failure_reasons"],
        "startup_history_scan_limit_segments": data["startup_history_scan_limit_segments"],
        "last_valid_quote_unknown_in_bounded_startup_scan": data["last_valid_quote_unknown"],
        "recorded_failure_sample_count": len(observations),
        "recorded_failure_segment_count": len(inv["recent_failures"]),
        "recorded_failures_with_tool_diagnostic": len(observed_diags),
        "recorded_failure_reason_counts": dict(Counter(q["data"]["reason"] for q in observations)),
        "recovery_live_tail_is_historical_not_a_current_numeric_segment": True,
        "recorded_failure_first_at_utc": utc(min(q["at_ms"] for q in observations)),
        "recorded_failure_last_at_utc": utc(max(q["at_ms"] for q in observations)),
        "single_common_tool_diagnostic": diagnostic,
        "market_calendar_does_not_authorize_quote": data["data_ready_from_calendar"] is False,
    }
    services = {}
    for name, record in runtime["services"].items():
        fields = record["fields"]
        services[name] = {"unit_sha256": record.get("unit_sha256"), **{
            k: fields.get(k) for k in ("LoadState", "ActiveState", "SubState", "UnitFileState", "MainPID", "NRestarts", "ExecMainStatus")}}
    sockets = [{"socket": Path(q["path"]).name, "lexists": q["lexists"]} for q in runtime["socket_metadata"]]
    journal_codes = {}
    for code in ("IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID", "TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed"):
        rows = [q for q in dep["recent_failure_journal"]["selected"] if code in q["message"]]
        assert rows
        journal_codes[code] = {"occurrences_in_bounded_selected_tail": len(rows),
                               "first_at_utc": rows[0]["at_utc"], "last_at_utc": rows[-1]["at_utc"],
                               "unit": rows[0]["unit"]}
    caches = []
    for row in dep["driver_cache"]:
        times = [q["metadata"].get("observed_at_ms") for q in row["quote_metadata"]]
        times = [t for t in times if type(t) is int]
        last = max(times) if times else None
        caches.append({"instrument": row["instrument"], "file_kind": row["file"],
                       "sha256": row["sha256"], "bytes": row["bytes"], "file_mtime_utc": utc(row["mtime_ms"]),
                       "latest_cached_quote_observed_ms": last, "latest_cached_quote_utc": utc(last),
                       "quote_walk_limit_reached": row["quote_walk_limit_reached"],
                       "last_error": row["projection"].get("last_error"),
                       "file_mtime_is_not_quote_authority": True})
    exports = []
    for row in dep["configured_export_caches"]:
        times = [q["metadata"].get("observed_at_ms") for q in row["newest_quote_metadata"]]
        times = [t for t in times if type(t) is int]
        last = max(times) if times else None
        exports.append({"instrument": row["instrument"], "source_file_sha256": row["sha256"],
                        "bytes": row["bytes"], "records": row["records"], "event_kinds": row["event_kinds"],
                        "parse_errors": row["parse_errors"], "latest_quote_observed_ms": last,
                        "latest_quote_observed_utc": utc(last),
                        "scope": "Existing JSON record metadata, not a new full source-chain replay."})
    roots = [{k: row.get(k) for k in ("label", "exists", "entry_count", "total_top_file_bytes")}
             for row in runtime["configured_roots"]]
    scalar_health = {k: v for k, v in health.items() if not isinstance(v, (dict, list))}
    scalar_health.update({k: health[k] for k in ("rule", "reasons", "counts")})
    scalar_health["status_sha256"] = inputs["fresh_source/admission_2_status.json"]["sha256"]
    scalar_health["source_prefix_count"] = len(health["source_prefixes"])
    scalar_health["probe_count"] = len(health["probes"])
    assert scalar_health["latest_source_quote_ms"] == clock["latest_valid_quote"]["observed_at_ms"]
    pins = {}
    for name in ("resident_feed.py", "shadow_source.py", "feed_health.py", "resident_live_source.py",
                 "resident_resource_guard.py", "resident_data.py", "hepta_operator_clients.py"):
        raw = (private/"fresh_source"/name).read_bytes()
        pins[name] = {"sha256": sha(raw), "bytes": len(raw)}
    raw_clock_sha = inputs["fresh_clock.json"]["sha256"]
    sanitized_clock = json.loads(json.dumps(clock))
    sanitized_clock["private_raw_result_sha256"] = raw_clock_sha
    sanitized_clock["latest_valid_quote"].pop("source_path")
    sanitized_clock["source_paths_omitted_from_public_aggregate"] = True
    assert not clock["source_errors"] and not clock["dataset_errors"] and not clock["new_paths_during_scan"]

    receipt_sets = [("discovery", read("fresh_inventory_receipt_v2.json")),
                    ("runtime", read("fresh_runtime_receipt.json")),
                    ("release_identity", read("fresh_release_receipt.json")),
                    ("cache_clock", read("fresh_cache_clock_receipt.json"))]
    combined = read("fresh_clock_dependency_receipts.json")
    receipt_sets += [("archive_clock", combined["Clock"]), ("dependency", combined["Dependency"])]
    receipts = []
    for label, record in receipt_sets:
        job, status = record["start"]["job"], record["status"]
        assert status["exit_code"] == 0 and status["state"] == "succeeded" and status["output_complete"] and status["output_durable"]
        receipts.append({"label": label, **{k: job[k] for k in ("id", "idempotency_key", "request_digest", "created_unix_ms")},
                         **{k: status[k] for k in ("exit_code", "state", "output_complete", "output_durable", "terminal_publication_confirmed", "timed_out", "cancelled")}})
    retired = read("fresh_inventory_retirement.json")
    retirement = {k: retired[k] for k in ("job_id", "request_digest", "fence_sha256", "future_original_launch_fenced",
                   "historical_execution_outcome", "current_process_quiescence_verified", "original_request_must_not_be_replayed")}
    report = {
        "schema": "hepta.wsp.configured-source-health-audit.v1",
        "scope": "Configured Pocket4 IB PAPER source and existing caches. Read-only historical observations; no causal claim that a code defect or model weight caused this outage.",
        "runtime_observed_at_utc": runtime["at_utc"], "dependency_observed_at_utc": dep["at_utc"],
        "read_only": True, "native_calls": 0, "network_requests_by_this_audit": 0,
        "production_writes": 0, "orders_sent": 0, "credential_reads": 0,
        "configuration_sha256": runtime["config_sha256"],
        "source_files": pins, "feed": feed, "services": services, "socket_metadata": sockets,
        "matching_proc_net_unix_entries": len(runtime["proc_net_unix_matches"]),
        "bounded_journal_rejection_codes": journal_codes,
        "configured_cache_root_inventory": roots, "driver_caches": caches, "export_caches": exports,
        "complete_driver_quote_metadata_clock_check": cache_clock,
        "configured_completed_history_source_count": len(runtime["completed_history_sources"]),
        "actual_trainer_completed_history_source_count": len(original_cfg["completed_history_sources"]),
        "actual_trainer_original_config_sha256": inputs["fresh_source/admission_1_3c84d73798023a82dd5957730d17ca1c62757581de9411bd0e777dfc3bb694fa.json"]["sha256"],
        "actual_trainer_runtime_release": Path(original_cfg["runtime_directory"]).name,
        "feed_runtime_release": Path(inv["current_runtime_directory"]).name,
        "canonical_owner_state": runtime["canonical_owner_state"],
        "canonical_owner_endpoint_configured": runtime["canonical_owner_endpoint_configured"],
        "source_health": scalar_health, "execution_release_identity": release,
        "prior_root_historical_source_observation": {
            "at_utc": old_http["at_utc"], "status": old_http["public_hour_head"]["status"],
            "retry_after": old_http["public_hour_head"]["retry_after"],
            "provider": "Dukascopy historical ticks", "new_requests_in_this_audit": 0,
            "distinct_from_configured_live_IB_source": True},
        "private_input_bindings": inputs,
        "discovery_inventory_erratum": "The initial discovery script iterated dict keys as paths for driver/export roots. Its known_root_inventory is excluded; runtime_probe.py uses dict values and supplies all published root inventory.",
        "conclusion": {
            "local_parser_or_health_defect_demonstrated": False,
            "observed_upstream_execution_recovery_rejection": True,
            "configured_fresh_alternate_cache_found": False,
            "gateway_binary_matches_selected_release_manifest": False,
            "offending_private_execution_branch_identified": False,
            "outage_repaired": False,
            "new_independent_efficacy_samples_obtained": 0,
        },
    }
    receipt_report = {"schema": "hepta.wsp.source-health-execution-receipts.v1", "completed_jobs": receipts,
                      "original_discovery_identity_retirement": retirement,
                      "original_unknown_history_not_claimed_absent": True,
                      "production_mutations_performed": False,
                      "scope": "Read-only subprocesses and isolated research files; remote supervisor job artifacts are bookkeeping."}
    for name, obj in (("result.json", report), ("clock_result.json", sanitized_clock), ("execution_receipts.json", receipt_report)):
        raw = (json.dumps(obj, indent=2, ensure_ascii=False)+"\n").encode()
        (output/name).write_bytes(raw)
        print(name, len(raw), sha(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.private_root, args.output)
