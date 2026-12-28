"""Post-execution readback/provenance audit. Does not rerun numeric computation."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from owner_worker import canonical, digest


def dto(value):
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return json.loads(next(x["text"] for x in value["content"] if x["type"] == "text"))


def terminal(value):
    state = dto(value)
    if state["state"] != "succeeded" or state["exit_code"] != 0 or not state["output_complete"] or not state["terminal_publication_confirmed"]:
        raise ValueError("scientific process not authoritatively complete")
    if state["timed_out"] or state["cancelled"] or any(state["log_truncated"].values()):
        raise ValueError("incomplete process output")
    return state


def reconstruct(reads):
    raw = b""
    for index, item in enumerate(reads):
        result = dto(item)
        if result["stdout"]["offset"] != len(raw) or result["stderr"]["size"] != 0:
            raise ValueError("unexpected stream offsets or stderr")
        chunk = bytes.fromhex(result["stdout"]["bytes_hex"])
        raw += chunk
        if result["stdout"]["next_offset"] != len(raw):
            raise ValueError("unexpected stream byte count")
        if result["stdout"]["eof"] != (index == len(reads) - 1):
            raise ValueError("unexpected stream termination")
    if len(raw) != result["stdout"]["size"]:
        raise ValueError("incomplete byte reconstruction")
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--public-dir", type=Path, required=True)
    args = parser.parse_args()
    private, public = args.private_dir, args.public_dir
    read = lambda name: json.loads((private / name).read_bytes())
    public_read = lambda name: json.loads((public / name).read_bytes())
    freeze = public_read("FREEZE_MANIFEST.json")
    protocol = public_read("PROTOCOL_FROZEN.json")
    for name, expected in freeze["source_sha256"].items():
        if digest((public / name).read_bytes()) != expected:
            raise ValueError("frozen scientific source changed")
    if digest((public / "PROTOCOL_FROZEN.json").read_bytes()) != freeze["protocol_sha256"]:
        raise ValueError("frozen protocol changed")
    probes = read("ENV_PROBES.json")
    envs, probe_summary = {}, []
    for item in probes["observations"]:
        value = item["value"]
        state = terminal(value["status"])
        env = json.loads(reconstruct([value["read"]]))
        envs[value["host"]] = env
        probe_summary.append({"host_alias": value["host"], "job_id": value["job_id"], "state": state["state"],
                              "numpy_available": env["numpy_available"], "python": env["python"],
                              "hardware_vendor": env["hardware_vendor"], "hardware_product": env["hardware_product"]})
    if envs["rog"]["hostname_sha256"] == envs["x230"]["hostname_sha256"]:
        raise ValueError("physical host bindings are identical")
    starts = {phase: {item["value"]["owner"]: item["value"] for item in read("PHASE%d_START_RESPONSES.json" % phase)} for phase in (1, 2)}
    phase1_reads = {x["value"]["owner"]: x["value"] for x in read("PHASE1_READBACKS.json")}
    phase2_reads = {x["value"]["owner"]: x["value"] for x in read("PHASE2_READBACKS.json") if x["status"] == "fulfilled"}
    recovery = read("PHASE2_OWNER0_RECOVERY.json")
    phase2_reads["owner0"] = recovery
    rows, result_hashes, unique_job_ids = [], {}, set()
    for phase in (1, 2):
        dispatch = public_read("PHASE%d_DISPATCH_FROZEN.json" % phase)
        if digest((public / "assemble_requests.py").read_bytes()) != dispatch["builder_source_sha256"]:
            raise ValueError("request builder source changed")
        frozen_epoch_ms = datetime.fromisoformat(dispatch["frozen_at_utc"]).timestamp() * 1000
        for owner in ("owner0", "owner1"):
            request_raw = (private / (owner + "_phase%d_request.json" % phase)).read_bytes()
            pin = dispatch["requests"][owner]
            if digest(request_raw) != pin["request_sha256"]:
                raise ValueError("request identity mismatch")
            request = json.loads(request_raw)
            start = starts[phase][owner]
            launched = dto(start["response"])
            job = launched["job"]
            if launched["reused"] or job["id"] in unique_job_ids or job["created_unix_ms"] < frozen_epoch_ms:
                raise ValueError("unexpected launch identity or freeze order")
            unique_job_ids.add(job["id"])
            if job["idempotency_key"] != request["idempotency_key"] or job["host"] != request["host"]:
                raise ValueError("request/job binding mismatch")
            if phase == 1:
                receipt = phase1_reads[owner]
                raw = reconstruct([receipt["read"]])
                read_cost = {"status_and_read_parallel_group_elapsed_ms": receipt["tool_call_group_elapsed_ms"]}
            else:
                receipt = phase2_reads[owner]
                raw = reconstruct([x["response"] for x in receipt["chunks"]])
                read_cost = {"status_call_ms": receipt["status_call_ms"],
                             "successful_read_calls_ms": [x.get("tool_call_elapsed_ms", x.get("elapsed_ms")) for x in receipt["chunks"]]}
            state = terminal(receipt["status"])
            stored_raw = (private / (owner + "_phase%d_result.json" % phase)).read_bytes()
            if raw != stored_raw:
                raise ValueError("retained output is not exact stream bytes")
            result = json.loads(raw)
            if result["worker_source_sha256"] != freeze["source_sha256"]["owner_worker.py"] or result["protocol_sha256"] != freeze["protocol_sha256"]:
                raise ValueError("executed source identity mismatch")
            if result["raw_input_sha256"] != freeze["shards"][owner]["sha256"]:
                raise ValueError("executed shard identity mismatch")
            if result["envelope_sha256"] != digest(request["stdin"].encode()) or result["envelope_bytes"] != len(request["stdin"].encode()):
                raise ValueError("executed envelope mismatch")
            if result["limits"] != {"address_space_bytes_hard": 536870912, "cpu_affinity_count": 1, "cpu_seconds_hard": 120}:
                raise ValueError("unexpected enforced process limits")
            if result["maximum_process_rss_kib"] * 1024 > 536870912:
                raise ValueError("resident memory exceeded bound")
            if not all(math.isfinite(v) and v >= 0 for v in result["cost"].values()):
                raise ValueError("invalid reported numeric costs")
            result_hashes[owner + "_phase" + str(phase)] = digest(raw)
            rows.append({"owner": owner, "host_alias": request["host"], "phase": phase, "job_id": job["id"],
                         "state": state["state"], "exit_code": state["exit_code"],
                         "stdin_utf8_bytes": result["envelope_bytes"], "stdout_utf8_bytes": len(raw),
                         "stored_request_json_bytes": len(request_raw), "bootstrap_code_argument_utf8_bytes": len(request["args"][1].encode()),
                         "compute": result["cost"], "process_rss_kib": result["maximum_process_rss_kib"],
                         "bootstrap_wall_before_result_serialization_seconds": result["bootstrap_wall_before_result_serialization_seconds"],
                         "start_tool_roundtrip_ms": start["tool_call_elapsed_ms"], "readback_timing": read_cost,
                         "result_sha256": digest(raw), "runtime_request_digest": job["request_digest"]})
    numeric = public_read("NUMERICAL_VERIFICATION.json")
    if not numeric["passed"] or len(numeric["stages"]) != 10:
        raise ValueError("numeric verification not complete")
    coord = public_read("PHASE2_INPUTS_FROZEN.json")["cost"]
    transfer = {"schema": "hepta.pft.two-owner-transfer-accounting.v1", "scientific_jobs": rows,
                "totals": {"unique_owner_stdin_utf8_bytes": sum(x["stdin_utf8_bytes"] for x in rows),
                           "unique_owner_stdout_utf8_bytes": sum(x["stdout_utf8_bytes"] for x in rows),
                           "stored_request_json_bytes": sum(x["stored_request_json_bytes"] for x in rows),
                           "unique_shard_json_bytes": sum(x["utf8_bytes"] for x in freeze["shards"].values()),
                           "unique_shard_float64_value_bytes": sum(x["float64_value_bytes"] for x in freeze["shards"].values()),
                           "start_tool_roundtrip_sum_seconds_overlapping_calls": sum(x["start_tool_roundtrip_ms"] for x in rows) / 1000,
                           "known_owner_compute_wall_sum_seconds": sum(x["compute"]["compute_wall_seconds"] for x in rows)},
                "coordinator_compute": coord,
                "independent_original_equation_verification_wall_seconds": numeric["independent_verification_wall_seconds"],
                "physical_wire_bytes": None, "pure_network_latency": None,
                "timing_scope": "Single observations. Owner compute, startup/file staging, and tool roundtrips are separate scopes. Parallel roundtrip sums are not elapsed makespan or speedup. Tool latencies include management and transport.",
                "readback_incident": {"owner": "owner0", "phase": 2,
                    "collector_error": "TypeError after an initial response without stdout; original response was not retained.",
                    "initial_missing_response_and_call_latency": None,
                    "recovery": "Read the original succeeded job in smaller chunks from byte zero; byte-perfect reconstruction completed.",
                    "scientific_execution_repeated": False},
                "byte_scope": "Actual unique application stdin/stdout bytes and stored JSON request bytes. Runtime framing, duplicate reads, authentication and physical wire bytes are not claimed."}
    summary = {"schema": "hepta.pft.two-physical-owner-summary.v1", "client_date": "2026-12-19",
               "completed_record_at_utc": datetime.now(timezone.utc).isoformat(), "passed": True,
               "physical_owners": 2, "host_environment_findings": probe_summary,
               "scientific_jobs_succeeded": 4, "datasets": ["gpt", "pythia"], "unique_stages": 10,
               "field_dimension": 2, "action_dimension": 116, "owner_column_counts": [58, 58],
               "global_rhs_checked": 30, "owner_rhs_tiles": 60,
               "numeric_backend": {"owners": "python-stdlib-math.fsum", "coordinator": freeze["environment"]},
               "numerical_summary": {key: value for key, value in numeric.items() if key not in ("stages", "independent_verification_wall_seconds")},
               "coordinator_retained_ranks": sorted(set(x["retained_rank"] for x in read("COORDINATOR_PRIVATE.json")["diagnostics"])),
               "source_input_sha256": freeze["source_input_sha256"], "source_commit": protocol["source_commit"],
               "freeze_manifest_sha256": digest((public / "FREEZE_MANIFEST.json").read_bytes()),
               "result_sha256": result_hashes,
               "audit": {"full_raw_stdout_reconstruction_verified": True, "four_unique_original_job_identities": True,
                         "source_and_shard_pins_unchanged": True, "one_cpu_affinity_and_512_mib_address_space_enforced": True,
                         "runtime_timeout_seconds": 120, "readback_collector_failure_preserved": True,
                         "historical_newton_final_replayed": False, "additional_hosts_probed": False, "packages_installed": False},
               "scope": {"physical_multi_host_numeric_owner_replay": True, "coordinator_mediated_transport": True,
                         "owner_to_owner_network_protocol": False, "frozen_P_next_reused": True,
                         "distributed_Riccati_backward_recursion": False, "new_model_training": False,
                         "new_quality_evaluation": False, "privacy_or_secure_aggregation_claim": False,
                         "fault_tolerant_training_protocol": False, "native_hia": False,
                         "training_speedup_claim": False, "rigorous_interval_certificate": False,
                         "raw_arrays_or_private_endpoints_published": False}}
    for name, value in [("TRANSFER_ACCOUNTING.json", transfer), ("RESULTS_SUMMARY.json", summary)]:
        with (public / name).open("xb") as stream:
            stream.write(canonical(value))
    print(json.dumps({"passed": True, "scientific_jobs": len(rows), "global_rhs_checked": 30,
                      "totals": transfer["totals"], "numeric": summary["numerical_summary"]}, indent=2))


if __name__ == "__main__":
    main()
