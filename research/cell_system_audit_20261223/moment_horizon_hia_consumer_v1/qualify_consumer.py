"""One fixed public HIA lifecycle, with no numerical solver or training import."""
from dataclasses import asdict
import json
from pathlib import Path
import threading
import time

from scripts.hepta_cells.hia_moment_horizon_consumer import HiaMomentHorizonConsumer, HorizonExpired
from boundary_checks import boundary_checks
from qualification_checks import check_observation, response_faults, verify_measurements
from service_workflow import RecordedService, Workflow, require, save


def qualify(output, protocol):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_agent_service import HIAAgentService

    here = Path(__file__).resolve().parent
    representatives = json.loads((here / "REPRESENTATIVES_V1.json").read_bytes())
    ordered = representatives["cases"]
    frames = {row["role"]: row for row in ordered}
    require(len(ordered) == len(frames) == 20
            and [row["old_order"] for row in ordered] == sorted(row["old_order"] for row in ordered),
            "fixed representative identity/order changed")
    require([row["role"] for row in ordered] == protocol["representative_order"], "roster changed")
    source = (here.parent / "moment_horizon_dyadic_v1" / "cell_moment_horizon_dyadic.hepta").read_bytes()
    canonical = assemble_program(source).canonical_bytes
    save(output / "CANONICAL_CORE.json", canonical)
    save(output / "REPRESENTATIVES_AT_START.json", (here / "REPRESENTATIVES_V1.json").read_bytes())
    state = output / "service-state"
    (output / "inputs").mkdir()
    service = HIAAgentService(state, artifact_roots=(output / "inputs",))
    recorded = RecordedService(service, output)
    workflow, consumer = None, None
    measured_counts, lease_rows = None, []
    completed = {}

    def retain_observation(index, role, observation, active, *, currentness="current"):
        call_state = json.loads(active.last_call_json)
        check_observation(observation, frames[role], call_state, current=currentness == "current")
        workflow.retain_refs(json.loads(observation.public_evidence_json))
        row = {**asdict(observation), "buffers": [data.hex() for data in observation.buffers],
               "index": index, "role": role, "frame": frames[role]["label"],
               "source_hex": frames[role]["source_hex"], "currentness": currentness,
               "action_delivered": observation.action if currentness == "current" else None,
               "consumer_state": call_state}
        save(output / "leases" / f"{index:02d}.json", row)
        lease_rows.append(row)
        completed.setdefault(role, observation)

    def invoke_recorded(active, role, index, deadline):
        save(output / "leases" / f"{index:02d}.intent.json", {"role": role, "deadline_ns": deadline,
             "source_hex": frames[role]["source_hex"], "actual_before_ns": time.monotonic_ns()})
        try:
            return active.invoke(bytes.fromhex(frames[role]["source_hex"]), deadline_ns=deadline)
        finally:
            save(output / "leases" / f"{index:02d}.state.json", {
                "consumer_state": json.loads(active.last_call_json) if active.last_call_json else None,
                "actual_after_ns": time.monotonic_ns()})

    try:
        workflow = Workflow(recorded, output, protocol)
        binding, measured = workflow.activate(ordered, source, canonical)
        measured_counts = verify_measurements(measured, ordered)
        require(measured_counts == {"evaluation_native_calls": 40, "evaluation_vm_cases": 40},
                "fixed evaluation accounting changed")
        save(output / "EVALUATION_CHECK.json", measured_counts)
        save(output / "BINDING.json", asdict(binding))
        consumer = HiaMomentHorizonConsumer(recorded, binding)
        for index, role in enumerate(protocol["serial_lease_roles"]):
            if index == 8:
                before = recorded.inspect_slot(binding.slot)
                require(before["in_flight_leases"] == 0, "cold reopen requires no active leases")
                save(output / "BEFORE_COLD_REOPEN.json", before)
                service.close()
                service = None
                service = HIAAgentService(state, artifact_roots=(output / "inputs",))
                recorded.service = service
                consumer = HiaMomentHorizonConsumer(recorded, binding)
            observation = invoke_recorded(consumer, role, index, time.monotonic_ns()+protocol["host_delivery_window_ns"])
            retain_observation(index, role, observation, consumer)
        require(len(lease_rows) == 10 and [row["action"] for row in lease_rows[:3]] == [0, 1, 2],
                "serial lease coverage changed")
        require(recorded.inspect_slot(binding.slot)["in_flight_leases"] == 0,
                "worker stage requires completed prior leases")
        worker_result = {}

        def worker():
            try:
                local = HiaMomentHorizonConsumer(recorded, binding)
                observation = invoke_recorded(local, "h2_action0", 10,
                                              time.monotonic_ns()+protocol["host_delivery_window_ns"])
                worker_result.update(consumer=local, observation=observation)
            except BaseException as error:
                worker_result["error"] = error

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join()  # Sequential qualification; not a general concurrency claim.
        if "error" in worker_result:
            raise worker_result["error"]
        retain_observation(10, "h2_action0", worker_result["observation"], worker_result["consumer"])
        for index, phase in ((11, "after_result"), (12, "after_release")):
            clock_values = iter(protocol[phase+"_clock_ns"])
            expiring = HiaMomentHorizonConsumer(recorded, binding, clock_ns=lambda: next(clock_values))
            try:
                invoke_recorded(expiring, "h2_action1", index, 1)
            except HorizonExpired as error:
                require(error.phase == phase and error.completed_observation is not None
                        and error.completed_observation.action is None,
                        "expiry did not follow the declared real completion phase")
                retain_observation(index, "h2_action1", error.completed_observation, expiring,
                                   currentness="expired_"+phase)
            else:
                raise ValueError("injected expiry unexpectedly delivered an action: "+phase)
            save(output / ("EXPIRY_CLOCK_"+phase+".json"), {
                 "dependency_injected_ns": protocol[phase+"_clock_ns"], "deadline_ns": 1,
                 "actual_wall_recording_uses_unmodified_time_monotonic_ns": True})
        first = completed["h1_action0"]
        default = json.loads((here / "DEFAULT_SCALAR_PROFILE.json").read_bytes())
        boundaries = boundary_checks(recorded, consumer, json.loads(first.public_evidence_json),
            bytes.fromhex(frames["h1_action0"]["source_hex"]), default, output)
        before_faults = recorded.sequence
        faults = response_faults(first, completed["zero_h2"], frames, output)
        require(recorded.sequence == before_faults, "diagnostic copies caused service activity")
        snapshot = recorded.inspect_slot(binding.slot)
        require(snapshot["in_flight_leases"] == 0, "active lease remains")
        save(output / "SLOT_AFTER.json", snapshot)
        require(recorded.counts == {"acquire_attempts": 15, "acquire_returns": 15, "invoke_attempts": 18,
                "invoke_confirmed_returns": 13, "release_attempts": 15, "release_returns": 15},
                "observed public lifecycle count differs from frozen plan")
        require(len(lease_rows) == 13 and len(boundaries) == 13 and len(faults) == 12, "fixed totals changed")
        return {"status": "PASS", **measured_counts, "public_lifecycle_counts": recorded.counts,
                "lease_f0_calls": len(lease_rows), "total_observed_f0_calls": 40+len(lease_rows),
                "normal_observations": 11, "after_result_expiry_refusals": 1, "after_release_expiry_refusals": 1,
                "host_api_rejections": len(boundaries), "retained_response_rejections": len(faults),
                "numerical_oracle_calls": 0, "zero_optimization_claim": True,
                "default_installation_changed": False, "owner_MEM_calls": 0,
                "Cell_commits": 0, "scorer_receipts": 0, "D": 0, "E": 0, "new_training": 0}
    finally:
        if workflow is not None:
            save(output / "ARTIFACT_INDEX.json", workflow.artifacts)
        save(output / "PARTIAL_ACCOUNTING.json", {"public_lifecycle_counts": recorded.counts,
             "fully_checked_evaluation": measured_counts, "fully_checked_lease_rows": len(lease_rows),
             "unknown_total_is_not_filled_from_the_plan": True})
        if service is not None:
            service.close()  # Does not release or resolve an unknown lease.
