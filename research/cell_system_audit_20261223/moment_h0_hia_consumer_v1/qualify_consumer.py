"""One predeclared public-service qualification; no training or new data split."""

from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path

from scripts.hepta_cells.hia_moment_h0_consumer import (
    ConsumerRejected, HiaMomentH0Consumer, check_backend, decode_observation,
)
from case_inputs import lease_frames, load_cases, require, workload_case
from service_workflow import RecordedService, Workflow, save


def verify_measurements(measured, frames):
    require(measured["planned_cases"] == len(frames)
            and len(measured["observations"]) == len(frames), "case accounting differs")
    calls = 0
    for label in ("baseline", "candidate"):
        run = measured["native_runs"][label]["normal"]
        require(run["status"] == "returned" and run["termination_confirmed"] is True,
                "native batch did not terminate successfully")
        report = run["report"]
        require(report["complete"] is True and report["completed_cases"] == len(frames)
                and report["measured_calls"] == len(frames)
                and report["warmup"] == 0 and report["repetitions"] == 1, "native count differs")
        calls += report["measured_calls"]
    for index, (row, frame) in enumerate(zip(measured["observations"], frames, strict=True)):
        case = workload_case(frame)
        require(row["index"] == index and row["function"] == "f0" and row["arguments"] == case["arguments"],
                "workload order or input changed")
        for label in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
            observed = row[label]
            require({key: observed[key] for key in ("status", "values", "buffers")} == case["expected"],
                    "complete output hash or status differs from independent oracle")
            if label.endswith("native"):
                require(observed["mismatch"] is False, "native mismatch flagged")
    return calls


def boundary_checks(service, consumer, original, source, default_profile, output):
    from hepta.hia_agent_store import AgentRejected

    records = []

    def reject(label, fn, expected_code=None):
        try:
            fn()
        except (ConsumerRejected, AgentRejected) as error:
            require(expected_code is None or (isinstance(error, AgentRejected)
                    and error.code == expected_code and error.phase == "admission"),
                    label + " rejected for an unexpected reason")
            records.append({"label": label, "exception": type(error).__name__,
                            "code": getattr(error, "code", None), "message": str(error)})
        else:
            raise ValueError(label + " unexpectedly succeeded")

    reject("observed_default_scalar_profile", lambda: check_backend(default_profile, default_profile["implementation"]))
    reject("host_nonbytes", lambda: consumer.invoke(bytearray(source)))
    reject("host_length_121", lambda: consumer.invoke(source + b"\0"))
    arguments = [{"bytes_hex": source.hex()}, {"byte_length": 64, "fill_byte": 0xA5},
                 {"byte_length": 0, "fill_byte": 0}]
    old_lease = original["lease"]
    reject("released_lease", lambda: service.invoke_lease(old_lease, "f0", arguments), "E_HIA_LEASE")
    lease = service.acquire_slot(consumer.binding.slot)
    may_release = True

    def checked_invoke(supplied_lease, function, values, expected_code):
        nonlocal may_release
        may_release = False
        try:
            returned = service.invoke_lease(supplied_lease, function, values)
        except AgentRejected as error:
            may_release = error.code == expected_code and error.phase == "admission"
            raise
        may_release = type(returned) is dict and returned.get("termination_confirmed") is True
        return returned

    try:
        changed = {**lease, "generation": "999"}
        reject("modified_lease_generation", lambda: checked_invoke(changed, "f0", arguments, "E_HIA_LEASE"), "E_HIA_LEASE")
        too_large = [{"byte_length": 129, "fill_byte": 0}, *arguments[1:]]
        reject("wrapper_extent_129", lambda: checked_invoke(lease, "f0", too_large, "E_HIA_BUFFER_EXTENT"), "E_HIA_BUFFER_EXTENT")
        pointer = [{"bytes_hex": source.hex(), "pointer": 1}, *arguments[1:]]
        reject("snapshot_unknown_pointer", lambda: checked_invoke(lease, "f0", pointer, "E_HIA_ARGUMENTS"), "E_HIA_ARGUMENTS")
        reject("unknown_function", lambda: checked_invoke(lease, "not_exported", arguments, "E_HIA_ARGUMENTS"), "E_HIA_ARGUMENTS")
    finally:
        if may_release:
            require(service.release_slot(lease)["released"] is True, "boundary lease release failed")
        else:
            save(output / "BOUNDARY_PENDING_LEASE.json", {"lease": lease, "automatic_retry": False,
                 "action": "observe original invocation; do not release before confirmed termination"})
    require(len(records) == 8, "host/API boundary count changed")
    save(output / "BOUNDARIES.json", records)
    return records


def response_faults(evidence, source, buffers, output):
    def corrupt_missing(response):
        del response["buffers"][1]["artifact"]

    faults = [
        ("unconfirmed_termination", lambda r: r.update(termination_confirmed=False)),
        ("packed_abi_rejection", lambda r: r.update(status="abi_rejected", abi_status=1)),
        ("unstripped_packed_status", lambda r: r.update(values=[(1 << 32) | 64])),
        ("generation_changed", lambda r: r.update(generation="999")),
        ("missing_output_artifact", corrupt_missing),
        ("output_digest_changed", lambda r: r["buffers"][1].update(sha256="0" * 64)),
    ]
    rows = []
    for label, change in faults:
        response = deepcopy(evidence["response"])
        change(response)
        try:
            decode_observation(source, response, evidence["lease"], buffers)
        except ConsumerRejected as error:
            rows.append({"label": label, "message": str(error), "native_calls": 0,
                         "retained_response_fault_injection": True})
        else:
            raise ValueError(label + " unexpectedly accepted")
    save(output / "RESPONSE_FAULTS.json", rows)
    return rows


def qualify(output, protocol):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_service import HIAAgentService

    here = Path(__file__).resolve().parent
    frames, old_counts, factories = load_cases()
    selections = lease_frames(frames, factories)
    save(output / "FRAMES.json", [{**row, **{key: row[key].hex() for key in (
        "source", "output", "workspace", "expected")}} for row in frames])
    source = (here.parent / "moment_h0_native_v1" / "cell_moment_h0.hepta").read_bytes()
    canonical = assemble_program(source).canonical_bytes
    save(output / "CANONICAL_CORE.json", canonical)
    state = output / "service-state"
    (output / "inputs").mkdir()
    service = HIAAgentService(state, artifact_roots=(output / "inputs",))
    recorded = RecordedService(service, output)
    workflow = None
    try:
        workflow = Workflow(recorded, output, protocol["candidate_catalog_sha256"])
        batch_calls, bindings, start = 0, [], 0
        for index, size in enumerate(protocol["workload_sizes"]):
            binding, measured = workflow.qualify_workload(index, frames[start:start + size], source, canonical, protocol)
            batch_calls += verify_measurements(measured, frames[start:start + size])
            bindings.append(binding)
            start += size
        require(start == 2549 and batch_calls == 5098, "frozen total evaluation accounting changed")
        save(output / "BINDINGS.json", [asdict(binding) for binding in bindings])
        consumer = HiaMomentH0Consumer(recorded, bindings[0])
        lease_rows, first_evidence, first_buffers = [], None, None
        for index, (label, frame) in enumerate(selections):
            if index == 8:
                service.close()
                service = None
                service = HIAAgentService(state, artifact_roots=(output / "inputs",))
                recorded.service = service
                consumer = HiaMomentH0Consumer(recorded, bindings[0])
            observation = consumer.invoke(frame["source"])
            require(observation.core_status == frame["status"] and observation.output == frame["expected"],
                    "actual consumer output differs from independent oracle")
            require((observation.action is None) == (not frame["legal"] or observation.mass == 0),
                    "Core rejection or zero mass produced an executable action")
            evidence = json.loads(observation.public_evidence_json)
            workflow.retain_refs(evidence)
            row = {**asdict(observation), "output": observation.output.hex(), "case": label,
                   "frozen_frame": frame["label"], "source_hex": frame["source"].hex()}
            lease_rows.append(row)
            if index == 0:
                first_evidence = evidence
                first_buffers = tuple(workflow.retain(record["artifact"]) for record in evidence["response"]["buffers"])
        require(len(lease_rows) == 10 and [row["action"] for row in lease_rows[:3]] == [0, 1, 2],
                "predeclared lease coverage changed")
        save(output / "LEASE_OUTPUTS.json", lease_rows)
        default = json.loads((here / "DEFAULT_SCALAR_PROFILE.json").read_bytes())
        boundaries = boundary_checks(recorded, consumer, first_evidence, selections[0][1]["source"], default, output)
        faults = response_faults(first_evidence, selections[0][1]["source"], first_buffers, output)
        snapshots = [recorded.inspect_slot(binding.slot) for binding in bindings]
        require(all(row["in_flight_leases"] == 0 for row in snapshots), "qualification left an active lease")
        save(output / "SLOTS_AFTER.json", snapshots)
        return {"status": "PASS", "old_frame_counts": old_counts, "evaluation_native_calls": batch_calls,
                "confirmed_lease_invocations": len(lease_rows), "total_observed_f0_calls": batch_calls + len(lease_rows),
                "host_api_rejections": len(boundaries), "retained_response_rejections": len(faults),
                "emit_requests": 10, "encoding_reemission_requests": 10,
                "adopted_task_slots": len(bindings), "zero_optimization_claim": True,
                "default_installation_changed": False, "owner_mem_calls": 0, "D": 0, "E": 0, "new_training": 0}
    finally:
        if workflow is not None:
            save(output / "ARTIFACT_INDEX.json", workflow.artifacts)
        if service is not None:
            service.close()
