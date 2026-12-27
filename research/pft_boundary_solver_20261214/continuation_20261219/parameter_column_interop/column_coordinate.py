"""Bounded prepare / single solve / seal-and-compare subprocess operations."""
import argparse
from pathlib import Path
import sys
import time

import numpy as np
import column_inputs as inputs
import column_reference as reference
import column_wire as wire


def owner_arrays(spec, packet_spec, request_spec, phase, owner, execution, source_sha):
    completion = wire.parse(wire.pinned(Path(spec["path"]), spec))
    wire.need(completion.get("schema") == "pft.parameter-column.owner-completion.v1"
              and completion.get("owner_id") == owner and completion.get("phase") == phase
              and completion.get("physical_origin") == execution["physical_origins"][owner]
              and completion.get("transport_verified") is True, "owner_completion_identity")
    wire.need(completion.get("packet") == packet_spec and completion.get("request") == request_spec,
              "owner_completion_packet_request")
    packet = wire.parse(wire.pinned(Path(packet_spec["path"]), packet_spec))
    request = wire.parse(wire.pinned(Path(request_spec["path"]), request_spec))
    response_spec = completion["response"]
    response = wire.parse(wire.pinned(Path(response_spec["path"]), response_spec, 16384))
    wire.response_identity(response, request, packet, source_sha)
    wire.need(request["owner_id"] == owner and request["phase"] == phase
              and request["run_id"] == execution["run_id"], "requested_owner_phase")
    if owner == 1:
        wire.need(completion.get("cloud_key") == execution["cloud_job_keys"][phase]
                  and completion.get("binding") == execution["registered_binding"], "physical_cloud_identity")
    if phase == "gram":
        wire.need(set(response["arrays"]) == {"K"}, "gram_response_fields")
        return wire.decode(response["arrays"]["K"], (18, 18), "<f8")
    wire.need(set(response["arrays"]) == {"U", "installed"}, "update_response_fields")
    return (wire.decode(response["arrays"]["U"], (64, 2), "<f8"),
            wire.decode(response["arrays"]["installed"], (2, 64), "<f4"))


def solve(root, prepared, request, execution, source_sha):
    arrays = wire.read_npz(Path(prepared["problem"]["path"]), prepared["problem"], ["B"])
    grams = [owner_arrays(request["owners"][owner], prepared["owners"][owner]["packet"],
        prepared["owners"][owner]["gram_request"], "gram", owner, execution, source_sha) for owner in (0, 1)]
    wire.write_json(root / "SOLVE_INTENT.json", {"run_id": execution["run_id"],
        "at_most_one_global_solve": True, "gram_merge_order": [0, 1], "owner_completions": request["owners"]})
    dual, gram, numerical = reference.global_dual(grams[0], grams[1], arrays["B"])
    saved = {"K0": grams[0], "K1": grams[1], "K": gram, "B": arrays["B"],
             "eigenvalues": np.asarray(numerical["gram_eigenvalues"], dtype="<f8")}
    if dual is not None:
        saved["dual"] = dual
    artifact = wire.write_npz(root / "FRESH_GLOBAL_SOLVE.npz", **saved)
    updates = []
    if numerical["accepted"]:
        for owner in (0, 1):
            packet_spec = prepared["owners"][owner]["packet"]
            packet = wire.parse(wire.pinned(Path(packet_spec["path"]), packet_spec))
            update = inputs.make_request(packet, packet_spec, "update", source_sha,
                                         dual=dual, stage1_record=request["owners"][owner])
            updates.append(wire.write_json(root / ("REQUEST_update_%d.json" % owner), update))
    value = {"schema": "pft.parameter-column.solve-result.v1", "run_id": execution["run_id"],
        "source_freeze_sha256": source_sha, "numerical": numerical, "artifact": artifact,
        "update_requests": updates, "gram_completions": request["owners"], "old_installed_array_materialized": False}
    return value, wire.write_json(root / "SOLVED.json", value)


def finalize(root, prepared, request, design, execution, source_sha):
    solved = wire.parse(wire.pinned(Path(request["solved"]["path"]), request["solved"]))
    wire.need(solved.get("schema") == "pft.parameter-column.solve-result.v1"
              and solved["source_freeze_sha256"] == source_sha and solved["run_id"] == execution["run_id"]
              and solved["numerical"]["accepted"] is True
              and solved["numerical"]["linear_solves_completed"] == 1, "single_solve_admission")
    wire.pinned(Path(solved["artifact"]["path"]), solved["artifact"])
    for owner in (0, 1):
        update_spec = solved["update_requests"][owner]
        update = wire.parse(wire.pinned(Path(update_spec["path"]), update_spec))
        wire.need(update["dual_sha256"] == solved["numerical"]["dual"]["sha256"]
                  and update["stage1_completion"] == solved["gram_completions"][owner],
                  "update_not_bound_to_fresh_global_solve")
    problem = wire.read_npz(Path(prepared["problem"]["path"]), prepared["problem"], ["A", "B", "parent"])
    partials = [owner_arrays(request["owners"][owner], prepared["owners"][owner]["packet"],
        solved["update_requests"][owner], "update", owner, execution, source_sha) for owner in (0, 1)]
    arrays, assembly = reference.assemble(problem["A"], problem["B"], problem["parent"], partials)
    comparison = inputs.seal_and_compare(root, arrays, assembly, design,
        {"source_freeze_sha256": source_sha, "prepared": request["prepared"],
         "solved": request["solved"], "update_completions": request["owners"]})
    value = {"schema": "pft.parameter-column.result.v1", "protocol_completed": True,
        "interop_passed": bool(assembly["proposal_gate_passed"] and comparison["word_identical"]),
        "run_id": execution["run_id"], "source_freeze_sha256": source_sha,
        "assembly": assembly, "comparison": comparison, "global_solve": solved,
        "exact_physical_owners": execution["physical_origins"],
        "new_model_forward_calls": 0, "new_model_mutations": 0, "historical_feature_reuse": True,
        "numerical_payload_bytes": {"per_owner": 23872, "both_owner_boundaries": 47744,
                                    "cross_host_colab_leg": 23872, "tcp_bytes_measured": False},
        "speedup_claim": False, "independent_data_ownership_claim": False,
        "failed_candidate_repaired_or_retried": False}
    return value, wire.write_json(root / "RESULT.json", value)


def main(argv=None):
    started, cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args(argv)
    admission = sys._pft_column_source_admission
    execution = admission["execution_protocol"]
    design = admission["design_protocol"]
    root = wire.safe(execution["output"])
    raw = wire.read(Path(args.request), 32768)
    wire.need(wire.sha(raw) == args.request_sha256, "coordinator_request_hash")
    request = wire.parse(raw)
    operation = request.get("operation")
    wire.need(request.get("run_id") == execution["run_id"] and operation in ("prepare", "solve", "finalize"),
              "coordinator_request_identity")
    try:
        source_sha = admission["freeze_sha256"]
        if operation == "prepare":
            value, artifact = inputs.prepare(root, design, execution, source_sha)
        else:
            prepared = inputs.verify_prepared(request["prepared"], source_sha, execution["run_id"])
            if operation == "solve":
                value, artifact = solve(root, prepared, request, execution, source_sha)
            else:
                value, artifact = finalize(root, prepared, request, design, execution, source_sha)
        receipt = {"operation": operation, "complete": True, "result": artifact,
            "numerical_accepted": value.get("numerical", {}).get("accepted"),
            "interop_passed": value.get("interop_passed"),
            "cost": {"wall_seconds": time.monotonic() - started, "cpu_seconds": time.process_time() - cpu,
                     "source_admission_and_import_charged_to_command_receipt": True}}
        wire.write_json(root / ("COORDINATOR_" + operation + "_RECEIPT.json"), receipt)
        print(wire.canonical(receipt).decode(), end="")
        return 0
    except BaseException as error:
        failure = {"operation": operation, "complete": False, "error_type": type(error).__name__,
                   "error": str(error), "automatic_retry": False,
                   "wall_seconds": time.monotonic() - started, "cpu_seconds": time.process_time() - cpu}
        wire.write_json(root / ("COORDINATOR_" + operation + "_FAILURE.json"), failure)
        print(wire.canonical(failure).decode(), end="")
        return 2
