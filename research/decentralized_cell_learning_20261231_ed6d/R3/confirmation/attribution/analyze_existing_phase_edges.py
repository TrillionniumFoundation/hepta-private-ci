"""Read-only phase-boundary statistics from retained CI reports.

This does not run a node, change policy, or infer unrecorded OS thread IDs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

REPORT = "from-zero-native/confirmation/report.json"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def integer(value):
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError("expected nonnegative integer or explicit unknown")
    return value


def difference(end, start):
    end, start = integer(end), integer(start)
    if end is None or start is None:
        return None
    if end < start:
        raise ValueError("decreasing interval")
    return end - start


def phase_map(rows):
    result = {}
    for row in rows:
        if row["phase"] in result:
            raise ValueError("duplicate native phase")
        result[row["phase"]] = row
    return result


def partition(native, before, after):
    if before is None or after is None:
        return {"state": "unknown", "reason": "missing_sample"}
    values = [integer(v) for v in [native["started_ns"], before["sample_started_ns"],
              before["sample_ended_ns"], after["sample_started_ns"],
              after["sample_ended_ns"], native["ended_ns"]]]
    if any(v is None for v in values) or native["wall_ns"] is None:
        return {"state": "unknown", "reason": "missing_clock"}
    if values != sorted(values):
        raise ValueError("sample windows not nested in native phase")
    parts = [values[i + 1] - values[i] for i in range(5)]
    if sum(parts) != integer(native["wall_ns"]):
        raise ValueError("native wall differs from boundaries")
    for sample in (before, after):
        if difference(sample["sample_ended_ns"], sample["sample_started_ns"]) != integer(sample["sample_wall_ns"]):
            raise ValueError("sample wall differs from boundaries")
    names = ["before_first_sample_ns", "first_sample_ns", "between_samples_ns",
             "second_sample_ns", "after_last_sample_ns"]
    return {"state": "observed_wall_partition", "native_wall_ns": native["wall_ns"],
            **dict(zip(names, parts)), "outside_counter_sample_envelope_ns": parts[0] + parts[4],
            "minimum_counter_read_separation_ns": values[3] - values[2],
            "maximum_counter_read_separation_ns": values[4] - values[1],
            "gap_cause": "unknown_without_thread_scheduler_evidence"}


def reserve(row):
    result = {k: row[k] for k in ["reserve_attempts", "reserve_budget_refusals", "reserve_granted",
              "reserve_other_refusals", "span", "requested_sleep_ns", "actual_sleep_wall_ns",
              "sleep_calls_started", "sleep_calls_completed"]}
    actual, requested = integer(row["actual_sleep_wall_ns"]), integer(row["requested_sleep_ns"])
    result["sleep_elapsed_minus_requested_ns"] = None if actual is None or requested is None else actual - requested
    result["difference_scope"] = "observed duration difference; not throttling or I/O attribution"
    return result


def host_partition(native):
    source = native["host_checkpoint_attribution"]
    total = next(row for row in native["host_checks"] if row["phase"] == "checkpoint")
    buckets = [row for row in source["buckets"] if row["calls"]["calls_started"]]
    equal = sum(row["calls"]["calls_started"] for row in buckets) == total["calls_started"]
    if source["all_checkpoint_calls_attributed"] and not equal:
        raise ValueError("complete Host attribution differs from aggregate")
    return {"scope": source["scope"], "count_matches_aggregate": equal,
            "all_checkpoint_calls_attributed": source["all_checkpoint_calls_attributed"],
            "aggregate": total, "buckets": buckets,
            "host_cpu_is_full_worker_cpu": native["host_cpu_is_full_worker_cpu"],
            "phase_cpu_excludes_scoped_workers": native["phase_cpu_excludes_scoped_workers"]}


def page_record(replay):
    native = replay["native_import_observation"]
    page_phases = phase_map(native["phases"])
    packets = {}
    for row in native["packets"]:
        if row["packet_index"] in packets:
            raise ValueError("duplicate packet index")
        packets[row["packet_index"]] = phase_map(row["phases"])
    kernel = native["kernel_cpu_observation"]
    selected, seen = [], set()
    for row in kernel["records"]:
        key = (row["packet_index"], row["phase"])
        if key in seen:
            raise ValueError("duplicate kernel phase record")
        seen.add(key)
        phases = page_phases if key[0] is None else packets[key[0]]
        phase = phases[key[1]]
        derived = partition(phase, row["before"], row["after"])
        parent = row["whole_parent_delta"]
        if derived["state"] == "observed_wall_partition" and parent is not None:
            if (parent["minimum_elapsed_ns"] != derived["minimum_counter_read_separation_ns"]
                    or parent["maximum_elapsed_ns"] != derived["maximum_counter_read_separation_ns"]):
                raise ValueError("counter separation differs from original bounds")
        selected.append({"packet_index": key[0], "phase": key[1], "wall_partition": derived,
                         "original_native_caller_cpu_ns": phase["thread_cpu_ns"],
                         "original_whole_parent_delta": parent,
                         "original_qualification_error": row["qualification_error"],
                         "os_tid": None, "os_tid_state": "not_recorded_in_original_artifact",
                         "scheduler_runqueue_delta_ns": None, "per_thread_throttled_ns": None})
    attribution = native["native_attribution"]
    page = attribution["page"]
    packet_rows = [{"packet_index": packet["packet_index"],
                    "cpu_waits": [reserve(row) for row in packet["attribution"]["cpu_waits"]],
                    "admission_persistence": packet["attribution"].get("admission_persistence")}
                   for packet in attribution["packets"]]
    return {"history_call_index": replay["history_call_index"],
            "replay_accepted": replay["replay_accepted"], "replay_error": replay["replay_error"],
            "selected_phase_edges": selected,
            "page_reserve_waits": [reserve(row) for row in page["cpu_waits"]] if page else None,
            "epoch_substeps": page["epoch_substeps"] if page else None,
            "packet_native_attribution": packet_rows, "host_checkpoint_partition": host_partition(native),
            "original_kernel_qualification": {key: kernel[key] for key in [
                "all_observed_intervals_qualified", "measurement_failures",
                "native_parent_identity_bound", "native_phase_snapshot_coherent"]}}


def workers(phase):
    result = []
    for row in phase["observations"]["records"]:
        if row["operation"] != 3 and not (row["operation"] == 1 and row["dispatch_accepted"] is True):
            continue
        cancellation = row["cancellation"]
        result.append({"connection_id": row["connection_id"], "operation": row["operation"],
                       "worker_entered_ns": cancellation["worker_entered_ns"],
                       "worker_returned_ns": cancellation["worker_returned_ns"],
                       "worker_scope_wall_ns": difference(cancellation["worker_returned_ns"], cancellation["worker_entered_ns"]),
                       "paid_task_queue_wait": row["paid_task_queue_wait"],
                       "response_write": row["response_write"], "lifecycle": row["lifecycle"],
                       "os_tid": None, "os_tid_state": "internal Rust ThreadId is checked; OS TID is not exported",
                       "connection_scope": "one listener observer; not a cross-host request identity"})
    return result


def analyze(artifacts):
    result = {"schema": "wsp-existing-phase-edge-readback-v1", "new_runtime_run": False,
              "qualification_granted": False, "clock_reconstruction": False, "lanes": {}}
    for lane in ("enabled", "disabled"):
        path = artifacts / ("ci_" + lane + ".zip")
        with zipfile.ZipFile(path) as archive:
            raw = archive.read(REPORT)
            report, source = decode(raw), decode(archive.read("source.json"))
            after = decode(archive.read("source-after.json"))
        if source != after:
            raise ValueError("original source identity changed")
        phases = [{"mode": phase["mode"], "workers": phase["workers"],
                   "original_deadline_ns": phase["requested_window_ns"],
                   "client_confirmed_before_original_window_end": phase["client_confirmed_before_original_window_end"],
                   "server_worker_scopes": workers(phase),
                   "pages": [page_record(row) for row in phase["independent_history_page_replay"]]}
                  for phase in report["phases"]]
        result["lanes"][lane] = {"source": source, "report_sha256": hashlib.sha256(raw).hexdigest(), "phases": phases}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.artifacts_root.resolve(strict=True))
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    tails = []
    for lane, item in result["lanes"].items():
        for phase in item["phases"]:
            for page in phase["pages"]:
                for edge in page["selected_phase_edges"]:
                    part = edge["wall_partition"]
                    if part["state"] == "observed_wall_partition":
                        tails.append({"lane": lane, "mode": phase["mode"], "page": page["history_call_index"],
                                      "packet": edge["packet_index"], "phase": edge["phase"],
                                      "after_last_sample_ns": part["after_last_sample_ns"]})
    print(json.dumps(sorted(tails, key=lambda row: row["after_last_sample_ns"], reverse=True)[:5], indent=2))


if __name__ == "__main__":
    main()
