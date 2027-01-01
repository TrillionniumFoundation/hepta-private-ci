"""Read existing CI artifacts; retain honest confirmation and cost evidence only.

This does not run a node, change a deadline, modify a repository, or qualify a
candidate. Missing required trace fields fail explicitly rather than becoming
an empty or successful observation.
"""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


REPORT = "from-zero-native/confirmation/report.json"
HARNESS = "from-zero-native/format-copy-source/tests/public_v3_from_zero.rs"
PARENT = "from-zero-native-host/actual-systemd-parent.log"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def select(row, keys):
    return {key: row[key] for key in keys}


def active_phases(rows):
    return [row for row in rows if row["started"]]


def client_call(row):
    keys = ["started_ns", "ended_ns", "elapsed_wall_ns", "client_thread_cpu_ns",
            "status", "returned_after_deadline", "returned_after_window"]
    result = select(row, keys)
    for key in ("packet_index", "height", "error"):
        if key in row:
            result[key] = row[key]
    return result


def server_record(row):
    keys = ["connection_id", "operation", "dispatch_accepted", "full_work_accepted",
            "challenge_wait", "grant_wait", "paid_task_queue_wait", "response_write",
            "lifecycle", "dispatch_thread_cpu_ns", "terminal_phase", "terminal_error_code"]
    return select(row, keys)


def replay_record(row):
    result = {key: value for key, value in row.items()
              if key not in ("native_import_observation", "prior_after", "next_after")}
    native = row["native_import_observation"]
    result["supplied_packets"] = native["supplied_packets"]
    result["measurement_failures"] = native["measurement_failures"]
    result["page_phases"] = active_phases(native["phases"])
    result["packet_phases"] = [
        {"packet_index": packet["packet_index"], "phases": active_phases(packet["phases"])}
        for packet in native["packets"]
    ]
    result["host_checks"] = native["host_checks"]
    result["native_cost_scope"] = select(native, [
        "clock_scope", "cpu_intervals_are_nested_not_additive",
        "host_checks_are_nested_not_additive", "host_cpu_includes_each_calling_thread",
        "host_cpu_is_full_worker_cpu", "phase_cpu_excludes_scoped_workers",
    ])
    attribution = native["host_checkpoint_attribution"]
    result["host_checkpoint_attribution"] = {
        key: value for key, value in attribution.items() if key != "buckets"
    }
    result["host_checkpoint_attribution"]["buckets"] = [
        bucket for bucket in attribution["buckets"] if bucket["calls"]["calls_started"]
    ]
    result["native_page_attribution"] = native["native_attribution"]["page"]
    kernel = native["kernel_cpu_observation"]
    result["kernel_cpu_observation"] = select(kernel, [
        "clock_scope", "cost_scope", "counter_scope", "has_control_authority",
        "all_observed_intervals_qualified", "measurement_failures",
        "native_parent_identity_bound", "native_phase_snapshot_coherent",
        "selected_phases",
    ])
    result["kernel_cpu_observation"]["records"] = [select(record, [
        "packet_index", "phase", "native_accepted", "native_returned",
        "qualification_error", "whole_parent_delta",
    ]) for record in kernel["records"]]
    return result


def phase_record(phase):
    keys = ["mode", "workers", "requested_window_ns", "business_started_ns",
            "confirmation_ended_ns", "client_confirmation_latency_ns",
            "client_confirmed_before_original_window_end", "client_confirmed_transactions",
            "finite_business_target_met", "independent_client_confirmation",
            "independent_final_confirmation_stage", "verification_errors",
            "independent_replay_and_confirmation_wall_ns",
            "independent_replay_and_confirmation_cpu_ns", "business_receive_clock"]
    result = select(phase, keys)
    submissions = phase["honest_submissions"]
    histories = phase["honest_history"]
    replays = phase["independent_history_page_replay"]
    result["honest_submissions"] = [client_call(row) for row in submissions]
    result["honest_history"] = [client_call(row) for row in histories]
    result["independent_history_page_replay"] = [replay_record(row) for row in replays]
    result["summary"] = {
        "submission_acknowledgements": sum(row["status"] == "ok" for row in submissions),
        "last_submission_ack_ended_ns": submissions[-1]["ended_ns"] if submissions else None,
        "history_response_count": len(histories),
        "successful_page_replays": sum(row["replay_accepted"] for row in replays),
        "failed_page_replays": sum(not row["replay_accepted"] for row in replays),
        "last_replay_ended_ns": replays[-1]["replay_ended_ns"] if replays else None,
        "history_rpc_wall_ns_sum": sum(row["elapsed_wall_ns"] for row in histories),
        "page_replay_wall_ns_sum": sum(row["replay_wall_ns"] for row in replays),
        "page_replay_caller_cpu_ns_sum": sum(row["replay_thread_cpu_ns"] for row in replays),
        "independent_final_confirmation_invoked": phase["independent_final_confirmation_stage"] is not None,
    }
    observations = phase["observations"]
    result["server_observation_integrity"] = select(observations, [
        "schema", "capacity", "records_not_retained", "counter_overflow", "measurement_failures",
        "monotonic_epoch_is_observer_local", "phase_parent_links_are_inclusive",
        "cpu_intervals_are_nested_not_additive",
    ])
    digest = phase["business_receive_clock"]["first_business_packet_body_digest"]
    matched = [row for row in observations["records"]
               if row["body_digest"] is not None and bytes(row["body_digest"]).hex() == digest]
    result["first_business_hello_digest_matches"] = [server_record(row) for row in matched]
    result["server_history_records"] = [server_record(row) for row in observations["records"]
                                         if row["operation"] == 3]
    result["server_accepted_submit_records"] = [server_record(row) for row in observations["records"]
                                                 if row["operation"] == 1 and row["dispatch_accepted"] is True]
    result["server_record_binding_limit"] = (
        "Only first_business_hello_digest_matches has the supplied hello-claimed body-digest link. "
        "Other selected records are operation/acceptance-class observations; no fabricated per-packet "
        "identifier or direct physical-network-byte claim is added."
    )
    result["phase_process_cost"] = phase.get("phase_process_cost")
    result["exact_original_window_cpu_ns"] = None
    result["exact_original_window_cpu_reason"] = (
        "Enabled process samples bracket setup/service spawn/workers joined/readback, not exactly "
        "the common traffic epoch and four-second endpoint. Disabled lacks this optional measure. "
        "Nested caller/Host/kernel intervals must not be added to a whole-process total."
    )
    return result


def extract(artifacts_root):
    result = {
        "schema": "wsp-readonly-confirmation-timeline-v1",
        "new_pressure_experiment_run": False,
        "deadline_changed": False,
        "acknowledgement_promoted_to_confirmation": False,
        "crypto_algorithm_or_hardness_analysis": False,
        "artifact_scope": "Read-only original CI confirmation timelines and resource-accounting observations.",
        "lanes": {},
    }
    prior_path = artifacts_root / "ci_confirmation_diagnosis.json"
    result["prior_diagnosis_sha256"] = sha(prior_path.read_bytes())
    for lane in ("enabled", "disabled"):
        artifact = artifacts_root / ("ci_" + lane + ".zip")
        with zipfile.ZipFile(artifact) as archive:
            raw = archive.read(REPORT)
            source = json.loads(archive.read("source.json"))
            source_after = json.loads(archive.read("source-after.json"))
            report = json.loads(raw)
            harness = archive.read(HARNESS)
            item = {
                "artifact_name": artifact.name,
                "artifact_sha256": sha(artifact.read_bytes()),
                "report_path": REPORT,
                "report_sha256": sha(raw),
                "report_schema": report["schema"],
                "source": source,
                "source_after": source_after,
                "source_identity_unchanged": source == source_after,
                "harness_sha256": sha(harness),
                "actual_systemd_parent": archive.read(PARENT).decode(),
                "phases": [phase_record(phase) for phase in report["phases"]],
            }
        result["lanes"][lane] = item
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = extract(args.artifacts_root.resolve(strict=True))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({lane: [phase["summary"] for phase in item["phases"]]
                      for lane, item in result["lanes"].items()}, indent=2))


if __name__ == "__main__":
    main()
