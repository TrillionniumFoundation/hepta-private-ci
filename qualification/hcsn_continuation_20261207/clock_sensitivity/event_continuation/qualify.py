"""Prefrozen new-input continuation, with every fresh process and step retained."""
import argparse
import copy
from dataclasses import replace
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "typed_backend"))
sys.path.insert(0, str(HERE))
from capsule_types import CapsuleIdentity, file_digest
from capsule_backend import source_module
from event_backend import adapter_pins
from event_stream import EventStreamV1, PERIOD_NS, canonical, sha
import state_codec

ORIGIN_ANCHOR = "c818150a6a6f30e5f8facee7bdfd399bec0e4e57e9e09c59fd9984ed8cf4d40d"
ORIGIN_MANIFEST = "910c965c03a231921e319efd5eb4333b7d67492eb317111e5141ebd329b75c56"
ORIGINAL_EVENTS = "0b1d58cccbfe873bee41676f03a7e1ee26b63c85417bece87902317d87ebee7e"


def write(path, value):
    Path(path).write_bytes(canonical(value) + bytes((10,)))


def compare_arrays(left, right):
    rows = []
    for name in ("capsule/arrays.npz", "READOUT.npz"):
        with np.load(left / name, allow_pickle=False) as a, np.load(right / name, allow_pickle=False) as b:
            if set(a.files) != set(b.files):
                raise AssertionError("array_roster_changed")
            for key in sorted(a.files):
                x, y = a[key], b[key]
                if x.shape != y.shape or x.dtype != y.dtype or x.tobytes() != y.tobytes():
                    raise AssertionError("state_or_output_not_bitwise_equal:" + key)
                rows.append({"file": name, "array": key, "shape": list(x.shape), "dtype": x.dtype.str,
                             "sha256": sha(x.tobytes())})
    return rows


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    began = time.perf_counter()
    origin = args.original / "structural_migration_v1_retry/results/base"
    events = args.original / "cold_dynamics_v1_retry/prepared/EVENTS.npz"
    for path, expected in ((origin / "ANCHOR.json", ORIGIN_ANCHOR),
                           (origin / "capsule/MANIFEST.json", ORIGIN_MANIFEST), (events, ORIGINAL_EVENTS)):
        if file_digest(path) != expected:
            raise ValueError("frozen_origin_changed:" + str(path))
    anchor = json.loads((origin / "ANCHOR.json").read_text())
    original_identity = CapsuleIdentity.from_verified(origin / "capsule", origin / "ANCHOR.json", anchor).record()
    with np.load(events, allow_pickle=False) as data:
        raw = data["raw"][:, :43].copy()
    if raw.shape != (4, 43, 5) or np.any(raw[:, 39, (1, 3)] != 0):
        raise ValueError("original_history_precondition")
    raw[:, 40:43] = np.asarray(((.25, 1, 0, 0, 0), (0, 0, 0, 0, 0), (0, 0, .75, 1, 0)), dtype=np.float64)
    episode = sha(b"hepta.new-event-mechanism.20261208.v1" + bytes.fromhex(ORIGIN_MANIFEST))
    members = tuple(f"original-900101-row-{i}" for i in range(4))
    stream = EventStreamV1.from_array(episode, members, raw)
    input_path = args.output / "INPUT.events"
    input_path.write_bytes(stream.to_bytes())
    pins = adapter_pins()
    write(args.output / "INPUT_SEAL.json", {
        "source_commit": args.source_commit, "source_sha256": {**pins, "qualify.py": file_digest(__file__)},
        "origin_checkpoint": original_identity, "input_sha256": file_digest(input_path),
        "prefix_at_start": stream.prefix(40), "prefix_after_two_frames": stream.prefix(42),
        "prefix_after_three_frames": stream.prefix(43), "input_identity": stream.identity(),
        "predeclared_positive_steps": 72, "predeclared_positive_kernel_calls": 216,
        "new_fits": 0, "new_populations": 0, "new_development_intervention_streams": 1,
        "old_unknown_recomputed": False, "old_clock_observed": 5, "old_clock_unknown": 1,
    })
    records = []

    def child(name, request, output=None, old_worker=False):
        req = args.output / (name + ".request.json")
        write(req, request)
        destination = args.output / name if output is None else output
        worker = HERE.parent / "typed_backend/capsule_worker.py" if old_worker else HERE / "worker.py"
        command = [sys.executable, "-I", "-B", str(worker), "--request", str(req),
                   "--request-sha256", file_digest(req), "--output", str(destination)]
        start = time.perf_counter()
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        stdout, stderr = process.communicate(timeout=60)
        receipt = {"name": name, "command": command, "spawned_pid": process.pid,
                   "returncode": process.returncode, "seconds": time.perf_counter() - start,
                   "stdout": stdout, "stderr": stderr}
        write(args.output / (name + ".process.json"), receipt)
        records.append({k: v for k, v in receipt.items() if k not in ("command", "stdout", "stderr")})
        write(args.output / "PROCESS_LEDGER.json", records)
        if process.returncode:
            raise AssertionError("worker_process_failed:" + name)
        value = json.loads(stdout)
        records[-1].update(status=value["status"], cost=value.get("cost"), receipt_pid=value.get("pid"))
        write(args.output / "PROCESS_LEDGER.json", records)
        return value

    def request(name, cp, start, end, operation="advance", input_stream=stream):
        path = input_path
        if input_stream != stream:
            path = args.output / (name + ".events")
            path.write_bytes(input_stream.to_bytes())
        return {"schema": "hepta.event-backend-request.v1", "operation_id": name,
                "adapter_sources": pins, "source_root": str(args.source_root), "checkpoint": cp,
                "operation": operation, "from_time_ns": start, "to_time_ns": end,
                "input": {"path": str(path), "sha256": file_digest(path)}}

    cp = {"kind": "origin", "folder": str(origin / "capsule"), "anchor_path": str(origin / "ANCHOR.json"),
          "identity": original_identity, "original_events_path": str(events), "episode": episode, "members": members}
    q1 = request("advance_two", cp, 40 * PERIOD_NS, 42 * PERIOD_NS)
    first = child("advance_two", q1)
    if first["status"] != "COMPLETED":
        raise AssertionError("first_new_input_failed:" + str(first))
    next_cp = {"kind": "event", "folder": str(args.output / "advance_two/capsule"),
               "anchor_path": str(args.output / "advance_two/ANCHOR.json"), "identity": first["checkpoint"]}
    read = child("cold_read", request("cold_read", next_cp, 42 * PERIOD_NS, 42 * PERIOD_NS, "read"))
    second = child("advance_three", request("advance_three", next_cp, 42 * PERIOD_NS, 43 * PERIOD_NS))
    direct = child("direct_three", request("direct_three", cp, 40 * PERIOD_NS, 43 * PERIOD_NS))
    if any(v["status"] != "COMPLETED" for v in (read, second, direct)):
        raise AssertionError("continued_new_input_failed")
    comparisons = {"cold_read": compare_arrays(args.output / "advance_two", args.output / "cold_read"),
                   "segmented_vs_direct": compare_arrays(args.output / "advance_three", args.output / "direct_three")}
    protected = []
    with np.load(origin / "capsule/arrays.npz", allow_pickle=False) as old, np.load(
            args.output / "advance_two/capsule/arrays.npz", allow_pickle=False) as new:
        for model in anchor["model_ids"]:
            name = model + "__slow.value"
            if old[name][:, 1].tobytes() != new[name][:, 1].tobytes() or np.max(abs(new[name][:, 0] - .25)) > 2e-15:
                raise AssertionError("new_write_did_not_preserve_unwritten_memory")
            protected.append(name)
    with np.load(args.output / "advance_two/capsule/arrays.npz", allow_pickle=False) as before, np.load(
            args.output / "advance_three/capsule/arrays.npz", allow_pickle=False) as after:
        for name in protected:
            if before[name][:, 0].tobytes() != after[name][:, 0].tobytes() or np.max(abs(after[name][:, 1] - .75)) > 2e-15:
                raise AssertionError("next_write_after_restore_did_not_retain_other_memory")
    rejected = []
    changed_raw = raw.copy()
    changed_raw[0, 41, 0] = .125
    changed = EventStreamV1.from_array(episode, members, changed_raw)
    cases = [
        ("changed_consumed_input", changed, 42 * PERIOD_NS, 43 * PERIOD_NS, "consumed_event_history_changed"),
        ("wrong_episode", replace(stream, episode="a" * 64), 42 * PERIOD_NS, 43 * PERIOD_NS, "history_episode_or_schema_changed"),
        ("wrong_members", replace(stream, members=tuple(reversed(members))), 42 * PERIOD_NS, 43 * PERIOD_NS, "history_episode_or_schema_changed"),
        ("wrong_start_clock", stream, 41 * PERIOD_NS, 43 * PERIOD_NS, "event_request_start_clock"),
        ("unaligned_target", stream, 42 * PERIOD_NS, 42 * PERIOD_NS + 1, "history_target_clock"),
    ]
    for name, inputs, start, end, reason in cases:
        result = child(name, request(name, next_cp, start, end, input_stream=inputs))
        if result["status"] != "REJECTED" or result["reason"] != reason or result["cost"]["kernel_attempts"] != 0:
            raise AssertionError("new_input_negative_failed:" + name)
        rejected.append({"name": name, "reason": reason, "steps": result["cost"]["state_steps"]})
    altered = args.output / "same_clock_other_coordinates"
    shutil.copytree(args.output / "advance_two/capsule", altered / "capsule")
    contract = json.loads((altered / "capsule/CONTRACT.json").read_text())
    contract["coordinate_identity"]["stage"] = "merged"
    for model in contract["models"]:
        model["coordinate_stage"] = "merged"
    write(altered / "capsule/CONTRACT.json", contract)
    write(altered / "capsule/MANIFEST.json", {n: file_digest(altered / "capsule" / n) for n in ("CONTRACT.json", "arrays.npz")})
    codec = source_module("qualification_original_codec", args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/structural_migration/capsule.py")
    changed_anchor = json.loads((args.output / "advance_two/ANCHOR.json").read_text())
    changed_anchor["components"] = state_codec.components(codec, contract)
    changed_anchor["manifest_sha256"] = file_digest(altered / "capsule/MANIFEST.json")
    changed_anchor["history"]["checkpoint_sha256"] = changed_anchor["manifest_sha256"]
    write(altered / "ANCHOR.json", changed_anchor)
    bad_cp = {"kind": "event", "folder": str(altered / "capsule"), "anchor_path": str(altered / "ANCHOR.json"),
              "identity": state_codec.identity(altered / "capsule", altered / "ANCHOR.json")}
    bad = child("reject_coordinates", request("reject_coordinates", bad_cp, 42 * PERIOD_NS, 43 * PERIOD_NS))
    if bad["status"] != "REJECTED" or bad["reason"] != "event_protected_origin_changed:coordinates" or bad["cost"]["kernel_attempts"] != 0:
        raise AssertionError("same_clock_coordinates_accepted")
    rejected.append({"name": "coordinates", "reason": bad["reason"], "steps": bad["cost"]["state_steps"]})
    old_request = {"schema": "hepta.population-backend-request.v1", "operation_id": "old_v1_rejects_new_profile",
                   "adapter_sources": {n: file_digest(HERE.parent / "typed_backend" / n) for n in ("capsule_types.py", "capsule_backend.py", "capsule_worker.py")},
                   "checkpoint": next_cp, "source_root": str(args.source_root), "operation": "read",
                   "from_time_ns": 42 * PERIOD_NS, "to_time_ns": 42 * PERIOD_NS}
    old = child("old_v1_rejects", old_request, old_worker=True)
    if old["status"] != "REJECTED" or old["reason"] != "coordinate_anchor_schema" or old["cost"]["kernel_attempts"] != 0:
        raise AssertionError("old_profile_accepted_new_event_state")
    replay = child("complete_replay", q1, args.output / "advance_two")
    if replay != first:
        raise AssertionError("duplicate_operation_reexecuted")
    pending = args.output / "pending"
    pending.mkdir()
    write(pending / "REQUEST.json", {"request_sha256": file_digest(args.output / "advance_two.request.json"), "request": q1})
    unresolved = child("pending_readback", q1, pending)
    if unresolved != {"status": "UNKNOWN", "dispatch": "READBACK_ONLY"}:
        raise AssertionError("pending_operation_reexecuted")
    cost = {name: sum(v["cost"][name] for v in (first, read, second, direct))
            for name in ("state_steps", "kernel_attempts", "kernel_calls", "kernel_seconds", "restore_seconds", "advance_seconds", "save_seconds", "read_seconds")}
    if cost["state_steps"] != 72 or cost["kernel_attempts"] != 216 or cost["kernel_calls"] != 216:
        raise AssertionError("unexpected_numerical_work")
    if len({r["spawned_pid"] for r in records}) != 13:
        raise AssertionError("fresh_process_roster")
    result = {"schema": "hepta.new-event-continuation-qualification.v1", "source_commit": args.source_commit,
              "contexts": len(anchor["model_ids"]), "model_ids": anchor["model_ids"], "cost": cost,
              "comparisons": comparisons, "retained_unwritten_memory": protected, "rejections": rejected,
              "old_v1_rejected_new_schema": True, "complete_receipt_replayed": True, "pending_remains_unknown": True,
              "distinct_spawned_pids": [r["spawned_pid"] for r in records], "seconds": time.perf_counter() - began,
              "parent_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "children_maxrss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              "new_fits": 0, "new_populations": 0, "new_intervention_streams": 1,
              "authority": "DENY_ALL", "hcsn_utility": "HOLD", "old_clock_observed": 5, "old_clock_unknown": 1}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): file_digest(p) for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps({k: result[k] for k in ("contexts", "cost", "seconds", "new_fits", "new_populations")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("original", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    run(parser.parse_args())
