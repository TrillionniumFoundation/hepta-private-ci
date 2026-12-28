"""SOURCE_ONLY entry for the unchanged, finite Q147 semantic tap diagnostic.

The source freezer supplies only immutable byte identities and the actually
collected runtime profile. This module performs no work on import.
"""
import hashlib
import json
import os
import signal
import stat
import sys
import time

from evidence_packets import ARTIFACT_NAMES, PacketSink, write_control
from private_inputs import restore_inputs
from semantic_runtime import Budget, Runtime, need, set_limits
from run_support_taps import run

KEY = "wsp601614-q147-semantic-support-taps-workspace-20261220-v78"
INPUT_PACKET_ROOT = '/tmp/q147-semantic-workspace-v78-601614/inputs'


def _identity(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 < before.st_size <= 1 << 20, "bounded frozen source")
        chunks = []
        remaining = before.st_size
        while remaining:
            b = os.read(fd, min(65536, remaining))
            need(bool(b), "complete frozen source read")
            chunks.append(b)
            remaining -= len(b)
        need(not os.read(fd, 1), "source did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size,
              before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size,
              after.st_mtime_ns, after.st_ctime_ns), "unchanged source descriptor")
        raw = b"".join(chunks)
        return {"path": path, "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest()}
    finally:
        os.close(fd)


def execute(config, entry_origin, source_root, output_root):
    """One invocation; failures retain an indexed actual prefix, never retry."""
    budget = Budget()
    counts = {}
    errors = []
    runtime = sink = bound = response = None
    actual_limits = runtime_evidence = audit = None
    scientific_body_returned = False
    source_pins = []
    source_paths = []
    need(config["schema"] == "q147-semantic-frozen-entry-workspace-v78"
         and config["scientific_key"] == KEY, "one declared diagnostic identity")
    need(os.path.isabs(source_root) and os.path.isabs(output_root)
         and os.path.isdir(source_root) and not os.path.islink(source_root)
         and os.path.isdir(output_root) and not os.path.islink(output_root),
         "new caller-owned source/output directories")
    work_root = os.path.join(output_root, "execution_inputs")
    try:
        actual_limits = set_limits()
        sink = PacketSink(output_root, budget.checkpoint)
        need(set(config["sources"]) == {
            "tap_exact.py", "observable_taps.py", "bind_support_taps.py",
            "support_tap_response.py", "run_support_taps.py", "private_inputs.py",
            "evidence_packets.py", "semantic_runtime.py", "semantic_entry.py"},
            "all and only reviewed numerical/entry source files")
        for name, pin in sorted(config["sources"].items()):
            budget.checkpoint("source_identity", name)
            observed = _identity(os.path.join(source_root, name))
            need({k: observed[k] for k in ("bytes", "sha256")} == pin,
                 "whole reviewed source bytes before input interpretation")
            source_pins.append(observed)
            source_paths.append(observed["path"])
        profile_bytes = (json.dumps(config["runtime_profile"], sort_keys=True,
                         indent=2, allow_nan=False)+"\n").encode()
        need({"bytes": len(profile_bytes),
              "sha256": hashlib.sha256(profile_bytes).hexdigest()} ==
             config["runtime_profile_pin"], "whole actual metadata profile bytes")
        parent = config["runtime_metadata_parent"]
        need(parent["scientific_key"] ==
             "wsp601614-q147-semantic-runtime-metadata-workspace-20261220-v76"
             and parent["metadata_completed"] is True
             and parent["collection_complete"] is True
             and parent["source_sha256"] ==
             "d8d2a97514b4aa6e1500967986291a23ffef823f636aa5e60e8c95d15164b0e4"
             and parent["metadata_scientific_calls"] == 0,
             "collected original metadata parent required before semantic data")
        need(parent["execution_environment"]=="workspace-isolated-subprocess"
             and parent["cloud_receipts_claimed"] is False
             and parent["supervisor_exit_code"]==0
             and parent["actual_child_identity_bound"] is True,
             "real locally collected metadata and child process identity")
        runtime = Runtime(config["runtime_profile"], source_paths,
                          entry_origin, budget.checkpoint)
        input_root = config["input_packet_root"]
        need(input_root==INPUT_PACKET_ROOT and os.path.isabs(input_root)
             and os.path.isdir(input_root) and not os.path.islink(input_root)
             and "HEPTA_PRIVATE_INPUT_ROOT" not in os.environ,
             "exact local frozen input root without cloud private attestation")
        packet = {"path": os.path.join(input_root, "SEMANTIC_INPUTS_FROZEN.zip"),
                  **config["input_packet"]}
        audit = runtime.install_audit(
            read_paths=[packet["path"]] +
                       [os.path.join(output_root, name) for name in ARTIFACT_NAMES],
            read_roots=[work_root],
            write_roots=[output_root])
        sink.emit("ENTRY_BINDING.json", {
            "schema": "q147-semantic-entry-binding-workspace-v78", "key": KEY,
            "runtime_metadata_parent": config["runtime_metadata_parent"],
            "execution_environment":"workspace-isolated-subprocess",
            "cloud_receipts_claimed":False,
            "runtime_profile_pin": config["runtime_profile_pin"],
            "sources": source_pins, "input_packet": packet,
            "input_index": config["input_index"], "limits": actual_limits,
            "entry_source_only_scientific_dispatch_is_external": True,
        })
        bound = restore_inputs(packet, config["input_index"], work_root,
                               budget.checkpoint)
        sink.emit("PATH_ONLY_INPUT_REBINDING.json", bound)

        def checkpoint(phase, item):
            budget.checkpoint(phase, item)
            if phase == "selected_world":
                runtime.fenv("world_%03d" % item)

        response = run(bound["manifest_pin"], bound["selection_pin"],
                       sink.emit, checkpoint, counts)
        scientific_body_returned = True
        runtime_evidence = runtime.finish()
        sink.emit("RUNTIME_BEFORE_AND_AFTER.json", runtime_evidence)
        sink.emit("COUNTS_AND_COST.json", {
            "counts": counts, "budget": budget.snapshot(),
            "actual_limits": actual_limits,
            "cost_scope": "one tap-diagnostic entry; metadata request cost excluded",
        })
    except BaseException as exc:
        errors.append({"phase": budget.last_phase,
                       "type": type(exc).__name__, "message": str(exc)[:2000]})
    finally:
        # Bounded, readback-only closeout retains partial frames and unused parts.
        # It never recomputes a feature, retries a write or disguises poison.
        index = None
        if sink is not None:
            try:
                index = sink.finish_parts()
            except BaseException as exc:
                errors.append({"phase": "finish_parts", "type": type(exc).__name__,
                               "message": str(exc)[:2000]})
        index_pin = None
        if index is not None:
            try:
                index_pin = write_control(output_root, "EVIDENCE_INDEX.json", index)
            except BaseException as exc:
                errors.append({"phase": "write_index", "type": type(exc).__name__,
                               "message": str(exc)[:2000]})
        scientific_completed = bool(scientific_body_returned and response is not None
            and runtime_evidence is not None and not errors and index_pin is not None
            and index is not None and not index["poisoned"]
            and index["all_part_prefix_bytes_read_back"]
            and index["record_attempts"] == index["completed_records"])
        result = {
            "schema": "q147-semantic-controlled-entry-result-workspace-v78", "key": KEY,
            "scientific_body_returned": scientific_body_returned,
            "scientific_completed": scientific_completed,
            "runtime_qualified": runtime_evidence is not None,
            "existing_proof_recomputed": False,
            "new_solver_calls": 0, "new_Actor_calls": 0, "new_DP_calls": 0,
            "model_parameter_writes": 0, "counts": counts,
            "budget": budget.snapshot(), "actual_limits": actual_limits,
            "output_index": index_pin,
            "output_poisoned": index is None or index["poisoned"],
            "runtime_denials": [] if runtime is None else runtime.denied,
            "errors": errors,
            "runtime_metadata_parent": config["runtime_metadata_parent"],
            "result_scope": "fixed saved 99-row support and all 129 member states only",
            "full18545_feasibility_or_model_quality_claimed": False,
            "entry_exit_code": 0 if scientific_completed else 2,
        }
        try:
            write_control(output_root, "RESULT.json", result)
        finally:
            signal.alarm(0)
    return result["entry_exit_code"]
