#!/usr/bin/env python3
"""Read-only reconstruction of one retained failed confirmation artifact.

This does not rerun Rust, grant native qualification, or replace a failed gate.
CPU sums below use disjoint actor/scope selections. Nested Host/work/settlement
and whole-parent samples are retained separately and never added to that sum.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path

ZIP_SHA256 = "c978aac822346705322024aebac8eb9205f227e8c4956bf308df0d8df42fcfe5"
Q = 4_294_967_291
N = 64
R = 8
CELLS = N * N
PROOF_BYTES = 4 + 3 * CELLS * 4 + 32
HEADER_BYTES = 318


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pon_hash(tag: bytes, *parts: bytes) -> bytes:
    h = hashlib.sha256(b"TRNM-PON1\0" + len(tag).to_bytes(2, "little") + tag)
    for part in parts:
        h.update(len(part).to_bytes(4, "little"))
        h.update(part)
    return h.digest()


def packet_material(wire_hex: str) -> dict:
    wire = bytes.fromhex(wire_hex)
    assert wire[:6] == b"PNH1\x01\x00"
    header = wire[:HEADER_BYTES]
    tx_count = int.from_bytes(wire[HEADER_BYTES:HEADER_BYTES + 2], "little")
    assert tx_count <= 256
    offset = HEADER_BYTES + 2
    for _ in range(tx_count):
        size = int.from_bytes(wire[offset:offset + 2], "little")
        assert 159 <= size <= 2048
        offset += 2 + size
    proof = wire[offset:]
    assert len(proof) == PROOF_BYTES and proof[:4] == b"PNW1"
    words = struct.unpack(f"<{3 * CELLS}I", proof[4:-32])
    assert all(word < Q for word in words)
    a_bytes = proof[4:4 + CELLS * 4]
    b_bytes = proof[4 + CELLS * 4:4 + CELLS * 8]
    task = pon_hash(b"task", a_bytes, b_bytes)
    assert task == header[278:310]
    challenge = pon_hash(b"challenge", header)
    assert pon_hash(b"ticket", challenge, proof[-32:]) <= header[118:150]
    noise_callbacks = 0
    for label in range(4):
        filled = 0
        counter = 0
        while filled < N * R:
            assert counter < 128
            block = pon_hash(b"noise", challenge, bytes([label]), counter.to_bytes(4, "little"))
            filled += min(sum(word < Q for word in struct.unpack("<8I", block)), N * R - filled)
            counter += 1
        noise_callbacks += counter
    return {
        "wire_sha256": hashlib.sha256(wire).hexdigest(),
        "height": int.from_bytes(header[102:110], "little"),
        "challenge": challenge.hex(),
        "packet_id": pon_hash(b"block", header, proof[-32:]).hex(),
        "input_sha256": hashlib.sha256(a_bytes + b_bytes).hexdigest(),
        "task": task.hex(),
        "inputs": a_bytes + b_bytes,
        "a": words[:CELLS],
        "b": words[CELLS:2 * CELLS],
        "product": words[2 * CELLS:],
        "noise_callbacks": noise_callbacks,
        "raw_callbacks": noise_callbacks + 2 * N + (N // R) ** 3 + (3 * N + R) + 3,
        "product_hit_callbacks": noise_callbacks + 2 * N + (N // R) ** 3 + 3,
    }


def known_sum(rows: list[dict], key: str) -> dict:
    values = [row.get(key) for row in rows]
    known = [value for value in values if isinstance(value, int) and not isinstance(value, bool)]
    return {
        "rows": len(rows), "known": len(known), "unknown": len(rows) - len(known),
        "known_cpu_ns": sum(known),
    }


def contained_call(row: dict, window: int) -> bool:
    end, elapsed = row.get("ended_ns"), row.get("elapsed_wall_ns")
    # elapsed is sampled after ended; end-elapsed is a conservative lower
    # bound on the actual call start (which precedes its CPU start sample).
    return isinstance(end, int) and isinstance(elapsed, int) and 0 <= end - elapsed <= end <= window


def phase_analysis(phase: dict) -> dict:
    window = phase["requested_window_ns"]
    cpu_parts = {}
    clients = {
        "attack_client_calls": [call for worker in phase["attacks"] for call in worker["calls"]],
        "honest_submit_calls": phase["honest_submissions"],
        "honest_history_calls": phase["honest_history"],
        "head_client_calls": phase["honest_heads"],
    }
    actor_scopes = {}
    for name, calls in clients.items():
        kept = [call for call in calls if contained_call(call, window)]
        cpu_parts[name] = known_sum(kept, "client_thread_cpu_ns")
        actor_scopes[name] = {"all_calls": known_sum(calls, "client_thread_cpu_ns"), "contained_calls": cpu_parts[name]}
    records = phase["observations"]["records"]
    offset = phase["business_receive_clock"]["traffic_epoch_in_observer_ns"]
    selected = []
    for record in records:
        life = record["lifecycle"]
        start, end = life.get("accepted_ns"), life.get("task_closed_ns")
        if isinstance(start, int) and isinstance(end, int) and offset <= start <= end <= offset + window:
            selected.append(record)
    cpu_parts["receiver_dispatch_owner"] = known_sum(selected, "dispatch_thread_cpu_ns")
    # Missing owner dispatch is not assumed zero. Some connections never
    # enter dispatch; the lower-bound sum counts only actually known samples.
    worker_rows = [row["cpu_settlement"] for row in selected if "cpu_settlement" in row]
    cpu_parts["receiver_scoped_workers"] = known_sum(worker_rows, "scoped_worker_cpu_ns")
    actor_scopes["receiver_dispatch"] = {
        "all": known_sum(records, "dispatch_thread_cpu_ns"),
        "contained": cpu_parts["receiver_dispatch_owner"],
        "contained_scoped_workers": cpu_parts["receiver_scoped_workers"],
        "selection": "accepted-to-task-closed envelope fully within original observer-mapped window",
    }
    replay_rows = []
    replay_selected = []
    partial_work_selected = []
    for index, replay in enumerate(phase["independent_history_page_replay"]):
        observer = replay["native_import_observation"]
        buckets = {row["owner_phase"]: row["calls"] for row in observer["host_checkpoint_attribution"]["buckets"]}
        work = buckets["work"]
        complete_window = 0 <= replay["replay_started_ns"] <= replay["replay_ended_ns"] <= window
        if complete_window:
            replay_selected.append({"cpu": replay["replay_thread_cpu_ns"]})
        else:
            # The observer is created after the enclosing replay starts. Its
            # latest recorded end precedes the replay end. These two facts bound
            # its epoch without pretending the two clocks start simultaneously.
            latest = max(row["last_ended_ns"] or 0 for row in observer["host_checks"])
            observer_epoch_upper = replay["replay_ended_ns"] - latest
            observer_epoch_lower = replay["replay_started_ns"]
            for packet in observer["packets"]:
                for span in packet["phases"]:
                    if span["phase"] == "work" and span["completed"]:
                        if observer_epoch_lower + span["started_ns"] >= 0 and observer_epoch_upper + span["ended_ns"] <= window:
                            partial_work_selected.append({"cpu": span["thread_cpu_ns"]})
        kernel = observer.get("kernel_cpu_observation") or {}
        samples = [sample for record in kernel.get("records", []) for sample in [record["before"], record["after"]] if sample]
        replay_rows.append({
            "index": index,
            "accepted": replay["replay_accepted"], "error": replay["replay_error"],
            "started_ns": replay["replay_started_ns"], "ended_ns": replay["replay_ended_ns"],
            "wall_ns": replay["replay_wall_ns"], "caller_cpu_ns": replay["replay_thread_cpu_ns"],
            "supplied_packets": observer["supplied_packets"],
            "work_host_calls": work["calls_started"], "work_host_cpu_ns": work["thread_cpu_ns"],
            "work_host_fraction_of_caller_cpu": work["thread_cpu_ns"] / replay["replay_thread_cpu_ns"],
            "kernel_optional_sample_cpu": known_sum(samples, "sample_calling_thread_cpu_ns"),
            "kernel_work_intervals": [record["whole_parent_delta"] for record in kernel.get("records", []) if record["phase"] == "work"],
            "packet_ids": [bytes(packet["packet_id"]).hex() for packet in observer["packets"] if packet["packet_id"]],
        })
    cpu_parts["complete_independent_replay_intervals"] = known_sum(replay_selected, "cpu")
    cpu_parts["contained_work_only_from_partial_replays"] = known_sum(partial_work_selected, "cpu")
    mutations = [record for record in records if record["operation"] == 1]
    negative = [record["work_rejection"] for record in mutations if "work_rejection" in record]
    return {
        "mode": phase["mode"], "window_ns": window,
        "confirmed": phase["client_confirmed_transactions"],
        "confirmation_latency_ns": phase["client_confirmation_latency_ns"],
        "finite_business_target_met": phase["finite_business_target_met"],
        "invariant_target_met": phase["invariant_target_met"],
        "no_attack_accepted": phase["no_attack_accepted"],
        "receiver_matches_valid_honest_prefix": phase["receiver_matches_valid_honest_prefix"],
        "full_native_state_equal": phase["full_native_state_equal"],
        "actor_scope_notes": actor_scopes,
        "disjoint_known_in_window_cpu_parts": cpu_parts,
        "disjoint_known_in_window_cpu_lower_bound_ns": sum(v["known_cpu_ns"] for v in cpu_parts.values()),
        "unknown_or_excluded": [
            "reactor authentication, I/O and loop overhead", "actor setup and JSON/diagnostic work outside chosen scopes",
            "partially observed boundary-crossing call CPU", "non-work fragments of boundary-crossing replay",
            "other processes in fixed parent", "missing clocks: never zero-filled",
        ],
        "not_added_nested_or_cross_window": {
            "attacker_whole_joined_thread_cpu_ns": phase["attacker_workers_cpu_ns"],
            "reader_whole_joined_thread_cpu_ns": phase["reader_cpu_ns"],
            "independent_whole_replay_cpu_ns": phase["independent_replay_and_confirmation_cpu_ns"],
            "server_full_work_cpu": known_sum(mutations, "full_work_thread_cpu_ns"),
            "server_mutation_dispatch_cpu": known_sum(mutations, "dispatch_thread_cpu_ns"),
        },
        "negative_cache": {
            "observed_rows": len(negative),
            "cached_rejection_returned": sum(row["cache"]["cached_rejection_returned"] for row in negative),
            "full_replay_started": sum(row["cache"]["full_replay_started"] for row in negative),
        },
        "replays": replay_rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact-zip", required=True, type=Path)
    ap.add_argument("--artifact-dir", required=True, type=Path)
    ap.add_argument("--source", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    assert sha(args.artifact_zip) == ZIP_SHA256
    root = args.artifact_dir / "from-zero-native"
    manifest_path = root / "manifest.json"
    report_path = root / "confirmation/report.json"
    manifest = json.loads(manifest_path.read_text())
    report = json.loads(report_path.read_text())
    assert manifest["failures"] == ["CONFIRMATION_TARGET"] and manifest["passed"] is False
    assert manifest["source_before"] == manifest["source_after"]
    material = [packet_material(wire) for wire in report["signed_honest_packets"]]
    assert len(material) == 7
    assert len({item["challenge"] for item in material}) == 7
    assert all(item["inputs"] == material[0]["inputs"] for item in material)
    a, b = material[0]["a"], material[0]["b"]
    product = tuple(sum(a[i * N + k] * b[k * N + j] for k in range(N)) % Q for i in range(N) for j in range(N))
    assert all(item["product"] == product for item in material)
    for item in material:
        for key in ["inputs", "a", "b", "product"]:
            del item[key]
    paths = [
        "trillionnium/crates/trnm-pon-node/tests/public_v3_from_zero.rs",
        "trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs",
        "trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs",
        "trillionnium/crates/trnm-pon-node/src/ingress/public_v3/work_rejection.rs",
        "trillionnium/crates/trnm-crypto-primitives/src/pon_work/task_product_facts.rs",
    ]
    original = manifest["source_before"]["commit"]
    for path in paths:
        retained = subprocess.check_output(["git", "show", f"{original}:{path}"], cwd=args.source)
        assert hashlib.sha256(retained).hexdigest() == sha(args.source / path)
    raw_calls = sum(item["raw_callbacks"] for item in material)
    possible_calls = material[0]["raw_callbacks"] + sum(item["product_hit_callbacks"] for item in material[1:])
    result = {
        "schema": "trnm-confirmation-failure-source-review-48de-v1",
        "artifact_zip_sha256": ZIP_SHA256,
        "manifest_sha256": sha(manifest_path), "report_sha256": sha(report_path),
        "native_tested_commit": original, "native_tested_tree": manifest["source_before"]["tree"],
        "original_failure_retained": manifest["failures"], "original_qualification_passed": False,
        "review_checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.source, text=True).strip(),
        "same_as_failed_source_files": {path: sha(args.source / path) for path in paths},
        "exact_honest_material": material,
        "independent_integer_product_checked": True,
        "scope_of_python_check": "wire extraction, exact A/B equality, canonical fields, task/ticket binding, integer product and callback-count derivation only; no native signature/state/transcript replay qualification",
        "product_reuse_derived_callbacks": {"raw": raw_calls, "first_cold_six_exact_product_hits": possible_calls, "saved": raw_calls - possible_calls, "fraction_saved": (raw_calls - possible_calls) / raw_calls},
        "phases": [phase_analysis(phase) for phase in report["phases"]],
        "budget_boundary": {
            "declared_cpu_rate": 0.25, "nominal_four_second_cpu_ns": 1_000_000_000,
            "quota_us": 25_000, "period_us": 100_000,
            "hard_exact_arbitrary_window_bound_established": False,
            "qualification": "period alignment, unmeasured actors and partial intervals prevent treating 0.25*T as a measured exact window total; use actual whole-parent counters separately",
            "attack_count_exogenous": False,
            "next_run_target_met_claimed": False,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "callback_derivation": result["product_reuse_derived_callbacks"], "in_window_known_cpu_lower_bounds_ns": {p["mode"]: p["disjoint_known_in_window_cpu_lower_bound_ns"] for p in result["phases"]}, "original_failure_retained": result["original_failure_retained"]}))


if __name__ == "__main__":
    main()
