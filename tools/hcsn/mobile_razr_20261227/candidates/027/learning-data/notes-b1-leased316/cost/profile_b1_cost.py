#!/usr/bin/env python3
"""Read-only cost accounting for one pinned historical 027 NPU B1 episode.

No phone calls or benchmarks. Percentiles describe dependent observations from
one workflow. QNN3004 includes applicable accelerator wait/resource acquisition;
it is not end-to-end latency, arithmetic-only time, or an HMX utilization metric.
"""
import argparse
import collections
import csv
import hashlib
import json
import math
from pathlib import Path
import tarfile

ARCHIVE_SHA = "96a4d648de734f4a08277ca9b825a0390a4d28a921950a0700847085b671c82a"
HEADER_CAPTURE_SHA = "175201fa2140aad822215de9ad1483cf8c01ce6f5a0aba43ea987287810e0788"
HEADER_SHA = "33f77196cc27519dc115a02fca4490d997a15d50e4872465d71dbe59125a3ed2"
SOURCE_MANIFEST_SHA = "381960e6e919350d1215362204335e4f174c4a95fbe0aae24c2b4acc7530b6a3"
TASK = "62c324d39d904cf7a1ef61246efe32e8"
BINDING = "937f9a842253f1cce6b616786a9656f7a64a9cfc19acaae77806e9711868261c"
PREFIX = "session/entry-1798802067394922274-capture/"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_ref(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def pinned(path, expected):
    raw = Path(path).read_bytes()
    need(digest(raw) == expected, "input pin: " + str(path))
    return raw


def stats(values):
    ordered = sorted(values)
    need(bool(ordered), "nonempty statistic")
    def quantile(q):
        position = (len(ordered) - 1) * q
        lo = math.floor(position)
        hi = min(lo + 1, len(ordered) - 1)
        return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)
    return {"count": len(ordered), "min": ordered[0], "p50": quantile(.5),
            "p95": quantile(.95), "max": ordered[-1], "sum": sum(ordered),
            "mean": sum(ordered) / len(ordered)}


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def write_csv(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def union_ns(intervals, start, end):
    clipped = sorted((max(start, a), min(end, b)) for a, b in intervals if b > start and a < end)
    total = 0
    last_start = last_end = None
    for a, b in clipped:
        need(a <= b, "valid interval")
        if last_end is None:
            last_start, last_end = a, b
        elif a <= last_end:
            last_end = max(last_end, b)
        else:
            total += last_end - last_start
            last_start, last_end = a, b
    return total + (last_end - last_start if last_end is not None else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "header-capture", "native-source-manifest", "native-source-dir", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    pinned(args.archive, ARCHIVE_SHA)
    capture = json.loads(pinned(args.header_capture, HEADER_CAPTURE_SHA))
    captured_files = json.loads(capture["content"][0]["text"])["files"]
    header = next(v for v in captured_files if v["path"].endswith("/QnnHtpProfile.h"))
    need(header["size"] == len(header["text"].encode()) == 24480 and
         header["sha256"] == digest(header["text"].encode()) == HEADER_SHA,
         "actual full QNN2.37 profile header")
    need("#define QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC 3004" in header["text"]
         and "#define QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_EXCL_WAIT_TIME_MICROSEC 3012" in header["text"],
         "actual profile event constants")
    source_manifest = json.loads(pinned(args.native_source_manifest, SOURCE_MANIFEST_SHA))
    need(any(v["sha256"] == HEADER_SHA and v["bytes"] == 24480
             for v in source_manifest["compiler_observed_dependencies"]), "header actually used by native build")
    source_refs = []
    for filename in ("lsq_qnn_bank.c", "htpa_bridge.c", "htpa_jni.c"):
        path = args.native_source_dir / filename
        row = next(v for v in source_manifest["staged_sources"] if Path(v["path"]).name == filename)
        raw = path.read_bytes()
        need(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "compiled timing source")
        source_refs.append({"local": file_ref(path), "original_compiled_source": row})
    with tarfile.open(args.archive, "r:xz") as archive:
        raw = {m.name: archive.extractfile(m).read() for m in archive.getmembers() if m.isfile()}
    index = {v["member"]: v for v in json.loads(raw["INDEX.private.json"])["files"]}
    values = {}
    for name, content in raw.items():
        if name.startswith(PREFIX) and "/" not in name[len(PREFIX):] and name.endswith(".json"):
            need(len(content) == index[name]["bytes"] and digest(content) == index[name]["sha256"],
                 "original primary file integrity")
            values[name] = json.loads(content)
    def ref(name):
        row = index[name]
        return {"archive_member": name, "original_host_path": row["source"],
                "bytes": row["bytes"], "sha256": row["sha256"]}
    native = sorted(((name, value) for name, value in values.items()
                     if value.get("schema") == "hepta.htp-dense-jni.receipt.v1"),
                    key=lambda item: item[1]["call_sequence"])
    need([v["call_sequence"] for _, v in native] == list(range(1, 196)), "195 original receipts once each")
    need(collections.Counter(v["operation"] for _, v in native) ==
         {"open": 1, "begin_event": 16, "dense": 176, "retire": 1, "close": 1}, "same original call population")
    for name, value in native:
        need(value["task_id"] == TASK and value["app_uid"] == 10481 and value["owner_pid"] == 12734
             and value["owner_tid"] == 8016 and value["runtime_binding_sha256"] == BINDING
             and value["success"] is True and value["code"] == 0, "same successful App owner")
        need(value["started_boottime_ns"] <= value["finished_boottime_ns"], "valid native timestamps")
    begins = {v["event_sequence"]: (n, v) for n, v in native if v["operation"] == "begin_event"}
    dense = []
    for name, v in native:
        if v["operation"] != "dense":
            continue
        q = v["raw_receipt"]
        need(q["positive_3004_count"] == len(q["positive_3004_us"]) == 1 and
             type(q["positive_3004_us"][0]) is int and q["positive_3004_us"][0] > 0 and
             v["raw_receipt_fresh"] is True and q["profile_complete"] is True and
             q["hardware_execute_observed"] is True and q["execute_rc"] == q["profile_rc"] == 0,
             "one actual positive typed3004 per dense")
        need(v["started_boottime_ns"] <= q["started_ns"] <= q["returned_ns"] <= q["admission_ns"]
             <= q["finished_ns"] <= v["finished_boottime_ns"], "nested CLOCK_BOOTTIME boundaries")
        slot = v["slot"]
        rows, cols = (64, 32) if slot == 0 else ((64, 64) if slot < 9 else (28, 71))
        dense.append({"call_sequence": v["call_sequence"], "event_sequence": v["event_sequence"],
                      "slot": slot, "java_weight_index": v["weight_index"], "rows": rows, "cols": cols,
                      "positive3004_us": q["positive_3004_us"][0],
                      "native_entry_to_receipt_clock_ns": v["finished_boottime_ns"] - v["started_boottime_ns"],
                      "entry_to_raw_start_ns": q["started_ns"] - v["started_boottime_ns"],
                      "raw_start_to_execute_return_ns": q["returned_ns"] - q["started_ns"],
                      "execute_return_to_admission_ns": q["admission_ns"] - q["returned_ns"],
                      "admission_to_raw_finish_ns": q["finished_ns"] - q["admission_ns"],
                      "raw_finish_to_receipt_clock_ns": v["finished_boottime_ns"] - q["finished_ns"],
                      "native_started_boottime_ns": v["started_boottime_ns"],
                      "native_finished_boottime_ns": v["finished_boottime_ns"],
                      "original_file": Path(name).name, "original_bytes": index[name]["bytes"],
                      "original_sha256": index[name]["sha256"]})
    slots = []
    for slot in range(11):
        selected = [d for d in dense if d["slot"] == slot]
        need(len(selected) == 16, "16 dependent samples per slot")
        qnn, jni = stats([d["positive3004_us"] for d in selected]), stats([d["native_entry_to_receipt_clock_ns"] for d in selected])
        slots.append({"slot": slot, "java_weight_index": slot * 2, "rows": selected[0]["rows"],
                      "cols": selected[0]["cols"], **{"positive3004_" + k + ("" if k == "count" else "_us"): v for k, v in qnn.items()},
                      "native_boundary_p50_ms": jni["p50"] / 1e6,
                      "native_boundary_p95_ms": jni["p95"] / 1e6})
    events = []
    for sequence in range(1, 17):
        calls = [d for d in dense if d["event_sequence"] == sequence]
        need([d["slot"] for d in calls] == list(range(11)), "ordered11dense event")
        begin_name, begin = begins[sequence]
        start, end = begin["started_boottime_ns"], calls[-1]["native_finished_boottime_ns"]
        dense_sum = sum(d["native_entry_to_receipt_clock_ns"] for d in calls)
        begin_wall = begin["finished_boottime_ns"] - start
        pairs = [(begin["finished_boottime_ns"], calls[0]["native_started_boottime_ns"])]
        pairs += [(a["native_finished_boottime_ns"], b["native_started_boottime_ns"]) for a, b in zip(calls, calls[1:])]
        need(all(a <= b for a, b in pairs), "nonoverlapping serial original JNI boundaries")
        gap = sum(b - a for a, b in pairs)
        need(end - start == begin_wall + dense_sum + gap, "event wall exact accounting")
        events.append({"event_sequence": sequence, "event_start_boottime_ns": start,
                       "last_dense_receipt_clock_boottime_ns": end,
                       "event_boundary_wall_ns": end - start, "begin_event_native_boundary_ns": begin_wall,
                       "dense_native_boundary_sum_ns": dense_sum, "unattributed_between_native_calls_ns": gap,
                       "positive3004_sum_us": sum(d["positive3004_us"] for d in calls),
                       "begin_original_file": Path(begin_name).name, "begin_original_sha256": index[begin_name]["sha256"],
                       "last_original_file": calls[-1]["original_file"], "last_original_sha256": calls[-1]["original_sha256"]})
    workflow_name = PREFIX + "after-capture-general-06.json"
    workflow = values[workflow_name]
    trace = workflow["hcsn_policy"]["owned_state_trace"]
    need(workflow["binding"]["task_id"] == trace["task_id"] == TASK, "same workflow clock domain")
    ready_name, cleanup_name = PREFIX + "after-capture-general-33.json", PREFIX + "after-capture-general-34.json"
    ready, cleanup = values[ready_name], values[cleanup_name]
    phase = {v["operation"]: (n, v) for n, v in native if v["operation"] in ("open", "retire", "close")}
    owner_start = trace["task_started_elapsed_ms"] * 1000000
    owner_end = cleanup["ended_elapsed_ms"] * 1000000
    workflow_start = workflow["began_elapsed_ms"] * 1000000
    workflow_final_ax_end = workflow["final_observation"]["completed_elapsed_ms"] * 1000000
    last_selection_end = trace["events"][-1]["elapsed_ms"] * 1000000
    need(trace["events"][-1]["kind"] == "selection_uncommitted", "last original workflow model marker")
    owner_init_end = ready["ready_elapsed_ms"] * 1000000
    phases = [
        {"boundary": "model_owner_recorded_start_to_ready", "ns": owner_init_end - owner_start, "resolution": "1ms recorded Android elapsedRealtime", "scope": "includes startup before/after nativeOpen; no cold-cache or cold-device claim"},
        {"boundary": "first_nativeOpen_entry_to_receipt_clock", "ns": phase["open"][1]["finished_boottime_ns"] - phase["open"][1]["started_boottime_ns"], "resolution": "ns CLOCK_BOOTTIME", "scope": "runtime/graphs and initial affine; excludes nativeAllocate and post-sample JSON/JNI publication"},
        {"boundary": "nativeRetire_entry_to_receipt_clock", "ns": phase["retire"][1]["finished_boottime_ns"] - phase["retire"][1]["started_boottime_ns"], "resolution": "ns CLOCK_BOOTTIME", "scope": "retirement gate, not resource cleanup"},
        {"boundary": "retire_receipt_clock_to_close_entry", "ns": phase["close"][1]["started_boottime_ns"] - phase["retire"][1]["finished_boottime_ns"], "resolution": "ns CLOCK_BOOTTIME", "scope": "unattributed interval, not measured QNN cleanup"},
        {"boundary": "nativeClose_entry_to_positive_cleanup_receipt_clock", "ns": phase["close"][1]["finished_boottime_ns"] - phase["close"][1]["started_boottime_ns"], "resolution": "ns CLOCK_BOOTTIME", "scope": "positive same-owner resource release; excludes later JSON/JNI publication"},
        {"boundary": "workflow_begin_to_final_content_AX_completion", "ns": workflow_final_ax_end - workflow_start, "resolution": "1ms recorded Android elapsedRealtime", "scope": "content readback boundary, not full workflow method return"},
        {"boundary": "workflow_begin_to_last_recorded_model_selection", "ns": last_selection_end - workflow_start, "resolution": "1ms recorded Android elapsedRealtime", "scope": "last model selection boundary, not full workflow method return"},
        {"boundary": "model_owner_recorded_start_to_cleanup_evidence_end", "ns": owner_end - owner_start, "resolution": "1ms recorded Android elapsedRealtime", "scope": "recorded model-owner span, not Start tap to task terminal"}]
    for row in phases:
        need(row["ns"] >= 0, "nonnegative original phase duration")
        row["ms"] = row["ns"] / 1e6
    observation_rows = []
    for name, value in values.items():
        if value.get("schema") == "hepta.general-app-observation.v1":
            need(value["task_id"] == TASK and value["complete"] is True, "same complete AX record")
            observation_rows.append({"original_file": Path(name).name, "original_sha256": index[name]["sha256"],
                                     "observation_id": value["observation_id"],
                                     "started_elapsed_ms": value["started_elapsed_ms"],
                                     "finished_elapsed_ms": value["finished_elapsed_ms"],
                                     "observed_span_ms": value["finished_elapsed_ms"] - value["started_elapsed_ms"]})
    need(len(observation_rows) == len({v["observation_id"] for v in observation_rows}) == 13, "13 unique raw AX records")
    observation_rows.sort(key=lambda v: v["started_elapsed_ms"])
    ax_intervals = [(v["started_elapsed_ms"] * 1000000, v["finished_elapsed_ms"] * 1000000) for v in observation_rows]
    event_intervals = [(v["event_start_boottime_ns"], v["last_dense_receipt_clock_boottime_ns"]) for v in events]
    need(union_ns(event_intervals, owner_start, owner_end) == sum(v["event_boundary_wall_ns"] for v in events),
         "all16event boundaries lie disjoint inside owner span")
    selected_workflow_events = [v for v in events if v["event_start_boottime_ns"] >= workflow_start
                                and v["last_dense_receipt_clock_boottime_ns"] <= last_selection_end]
    need([v["event_sequence"] for v in selected_workflow_events] == list(range(3, 17)), "workflow contains14events;2high-level events precede it")
    metrics = ("native_entry_to_receipt_clock_ns", "entry_to_raw_start_ns", "raw_start_to_execute_return_ns",
               "execute_return_to_admission_ns", "admission_to_raw_finish_ns", "raw_finish_to_receipt_clock_ns", "positive3004_us")
    aggregates = {key: stats([v[key] for v in dense]) for key in metrics}
    event_aggregates = {key: stats([v[key] for v in events]) for key in
                        ("event_boundary_wall_ns", "dense_native_boundary_sum_ns", "unattributed_between_native_calls_ns", "positive3004_sum_us")}
    workflow_span = last_selection_end - workflow_start
    workflow_event_ns = sum(v["event_boundary_wall_ns"] for v in selected_workflow_events)
    workflow_native_ns = sum(v["dense_native_boundary_sum_ns"] for v in selected_workflow_events)
    workflow_ax_ns = union_ns(ax_intervals, workflow_start, last_selection_end)
    summary = {"schema": "hepta.actual027.B1.historical-cost-profile.v1", "passed": True,
               "scope": "one historical AppUID10481 episode; no new phone run, benchmark, or model edit",
               "archive": file_ref(args.archive), "task_id": TASK, "original_start_job": "1a2d0f4c095-5600-567",
               "receipt_count": 195, "dense_count": 176, "event_count": 16, "independent_episode_count": 1,
               "percentile_method": "linear interpolation at (n-1)*q (type7); descriptive dependent within-episode samples",
               "header_capture": file_ref(args.header_capture),
               "actual_QNN237_header": {k: header[k] for k in ("path", "size", "sha256")},
               "header_contract": {"3004": "QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC",
                                   "unit": "microseconds; collector additionally checks QNN_PROFILE_EVENTUNIT_MICROSEC",
                                   "includes": "accelerator graph execution plus applicable wait/resource acquisition",
                                   "3012": "accelerator execution excluding applicable wait/resource acquisition; not retained in these receipts",
                                   "not": ["pure arithmetic timer", "Java/JNI end-to-end time", "HMX utilization", "TOPS measurement"]},
               "native_source_manifest": file_ref(args.native_source_manifest), "timing_source_refs": source_refs,
               "boundary_definitions": {"native_entry_to_receipt_clock_ns": "htpa_start at JNI function entry through timestamp before serialize formats JSON; includes GetDoubleArrayRegion, excludes JSON formatting, output arrays, NativeDense object creation and Java validation/journaling",
                    "event_boundary_wall_ns": "nativeBeginEvent entry through slot10 receipt timestamp; excludes final slot10 publication and later Java candidate/commit recording",
                    "raw_start_to_execute_return_ns": "input sentinel/conversion, profileCreate, scope checks and synchronous graphExecute; no separate graphExecute entry timestamp",
                    "execute_return_to_admission_ns": "profile traversal/free, output finite conversion, publication lock and admission clock",
                    "unattributed_between_native_calls_ns": "JSON/JNI publication, Java checks/receipt persistence, F64 recurrent math, scheduling and other work not individually timed"},
               "full_JNI_call_wall_available": False, "pure_graphExecute_wall_available": False,
               "cold_hardware_or_cache_state_known": False, "complete_workflow_method_return_clock_available": False,
               "dense_aggregates": aggregates, "event_aggregates": event_aggregates,
               "phase_durations": phases,
               "initial_affine": {"positive3004_us": phase["open"][1]["raw_receipt"]["positive_3004_us"], "separate_from176dense": True, "source": ref(phase["open"][0])},
               "workflow_accounting": {"boundary_wall_ns": workflow_span, "included_numeric_events": list(range(3, 17)),
                    "numeric_event_boundaries_ns": workflow_event_ns, "numeric_event_fraction": workflow_event_ns / workflow_span,
                    "dense_native_boundaries_ns": workflow_native_ns, "dense_native_fraction": workflow_native_ns / workflow_span,
                    "raw_AX_interval_union_ns": workflow_ax_ns, "raw_AX_interval_fraction": workflow_ax_ns / workflow_span,
                    "fractions_are_accounting_not_speedup_predictions": True},
               "source_refs": {"workflow": ref(workflow_name), "ready": ref(ready_name), "cleanup": ref(cleanup_name),
                               **{kind: ref(name) for kind, (name, _) in phase.items()}},
               "missing_component_timers": ["nativeAllocate", "per-SDK initialization phases", "graphExecute entry", "3012/3001/3002 values and full event tree", "JSON/JNI publication", "Java validation/journaling", "individual F64 operations", "whole workflow return"],
               "group6_measured": False, "speedup_claimed": False, "HMX_utilization_claimed": False,
               "new_phone_operations": 0, "new_benchmarks": 0}
    args.out.mkdir(parents=True, exist_ok=False)
    for filename, rows in (("slot_stats.csv", slots), ("dense_calls.csv", dense), ("event_costs.csv", events),
                           ("phase_costs.csv", phases), ("AX_observed_intervals.csv", observation_rows)):
        write_csv(args.out / filename, rows)
    summary["outputs"] = [file_ref(p) for p in sorted(args.out.glob("*.csv"))]
    summary["source"] = file_ref(__file__)
    write_json(args.out / "SUMMARY.json", summary)
    print(json.dumps({"passed": True, "result": file_ref(args.out / "SUMMARY.json"),
                      "dense_native_ms": aggregates["native_entry_to_receipt_clock_ns"]["sum"] / 1e6,
                      "reported3004_total_us": aggregates["positive3004_us"]["sum"],
                      "event_boundary_total_ms": event_aggregates["event_boundary_wall_ns"]["sum"] / 1e6,
                      "workflow_numeric_event_ms": workflow_event_ns / 1e6, "workflow_AX_union_ms": workflow_ax_ns / 1e6,
                      "phone_operations": 0}))


if __name__ == "__main__":
    main()
