"""True exit76 after a joint commit, then fresh DB-only continuation."""
from dataclasses import asdict
import os
from pathlib import Path
import time

import torch

from durable_real_forward_v1.durable_bridge import decode
from joint_state_v1.joint_owner import JointOwner
from qualification_helpers import private_torch_save
from state_codec import tree_digest

from . import capture_contract as contract
from .shared_capture_registry import SharedCaptureRegistry
from .functional_capture import SharedCaptureJoint
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, CRASH_ROUND, PREFIX, SUFFIX, RAW_FILES,
    accounting, final_view, identity, logical_emission_bytes, request_check, run_to_end,
    same_tree, semantic_control, totals, write_json)
from .qualification_negatives import stale_cases


def crash(args, evidence):
    registry = SharedCaptureRegistry(args.repo, args.inputs, args.input_manifest_sha256)
    evidence.registry = registry
    request = request_check(args, registry)
    parameters = registry.parameter_digests()
    owner = JointOwner.create(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    controller = SharedCaptureJoint.create(owner, request["run_id"], registry)
    evidence.controller = controller
    meter = AdmissionMeter(registry, controller)
    evidence.meter = meter
    controller.setup()
    original_complete = owner.complete_batch

    def exit_after_commit(batch_id, completions):
        frontiers = original_complete(batch_id, completions)
        if batch_id == "capture-round-01":
            committed = decode(completions[0].payload)
            view = owner.inspect(request["run_id"])
            if (committed["round"] != CRASH_ROUND or committed["progress"] != [2, 2]
                    or controller.joint.control["round"] != 1 or controller.joint.pending is None
                    or owner.inspect_batch(request["run_id"], batch_id)["outcome"] != "committed"
                    or view["run"]["used_operations"] != 7 or totals(meter.rows) != PREFIX
                    or registry.raw_attempts != {k: 1 for k in contract.KINDS}
                    or registry.raw_returns != registry.raw_attempts
                    or registry.parameter_digests() != parameters
                    or not torch.equal(args.rng_before, torch.get_rng_state())):
                raise ValueError("the fixed shared-capture committed crash boundary was not reached")
            evidence.stage = "committed_before_bridge_return"
            boundary = dict(schema="hepta.shared-capture-real-crash.v1", pid=os.getpid(),
                parent_pid=request["parent_pid"], exit_code=CRASH_CODE, batch_id=batch_id,
                bridge_returned=False, local_controller_round=1, local_pending=True,
                committed_controller=semantic_control(committed), owner=view,
                meter=meter.rows, admission_observations=meter.admission_observations,
                raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns,
                parameters_unchanged=True, global_rng_unchanged=True, native_invocations=0,
                tensor_snapshot_written=False, model_state_digests=committed["model_state_digests"])
            write_json(Path(args.output) / "CRASH_BOUNDARY.json", boundary)
            write_json(Path(args.output) / "CRASH_EXCEPTION_CONTEXT.json", evidence.capture())
            os._exit(CRASH_CODE)
        return frontiers

    owner.complete_batch = exit_after_commit
    for index in range(CRASH_ROUND):
        if time.monotonic() >= args.deadline:
            raise TimeoutError("complete crash qualification deadline reached")
        evidence.stage = "crash_round:" + str(index)
        controller.dispatch_round()
    raise AssertionError("intentional post-commit crash did not occur")


def resume(args, evidence):
    missing = []
    for name in RAW_FILES:
        path = Path(args.inputs) / name
        if path.exists() or path.is_symlink():
            raise ValueError("fresh resume must have neither raw view: " + name)
        missing.append(name)
    registry = SharedCaptureRegistry(args.repo, args.inputs, args.input_manifest_sha256, deny_raw=True)
    evidence.registry = registry
    request = request_check(args, registry)
    parameters = registry.parameter_digests()
    owner = JointOwner(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    previous = owner.inspect(request["run_id"])
    if (previous["run"]["used_operations"] != 7 or len(previous["processes"]) != 3
            or any(row["epoch"] != 0 for row in previous["processes"])):
        raise ValueError("resume owner is not the exact committed source-view frontier")
    controller = SharedCaptureJoint.restore(owner, request["run_id"], registry)
    evidence.controller = controller
    restored = controller.observe()
    if (controller.joint.control["round"] != CRASH_ROUND
            or controller.joint.control["progress"] != [2, 2]
            or any(row["epoch"] != 1 for row in restored["processes"])
            or accounting(previous) != accounting(restored)):
        raise ValueError("all three members must fence together without a new reservation")
    meter = AdmissionMeter(registry, controller)
    evidence.meter = meter
    negatives = stale_cases(controller, registry, meter, Path(args.output), evidence, previous)
    replay_before = contract.canonical(dict(meter=meter.rows, run=restored["run"]))
    storage_before = owner.storage_receipt(request["run_id"])
    replays, serialized_freed = [], 0
    for kind in contract.KINDS:
        operation = "capture-round-01:" + kind
        member = controller.joint.members[kind]
        a = controller.joint.committed_emission(kind, operation)
        b = controller.joint.committed_emission(kind, operation)
        expected = member.payload["history"][-1]
        if (not same_tree(a, b) or not torch.equal(a, expected)
                or a.untyped_storage().data_ptr() == expected.untyped_storage().data_ptr()):
            raise ValueError("committed crash emission replay differs from the restored history")
        row = owner.read_committed(request["run_id"], operation, member.binding)
        serialized_freed += len(row["emission"])
        first = owner.acknowledge(request["run_id"], operation, member.binding, row["emission_digest"])
        second = owner.acknowledge(request["run_id"], operation, member.binding, row["emission_digest"])
        if first is not True or second is not False:
            raise ValueError("local outbox acknowledgement must be idempotent")
        replays.append(dict(kind=kind, operation_id=operation, tensor_digest=tree_digest(a),
            logical_bytes=a.numel() * a.element_size(), acknowledged_once=True, repeat_ack=False))
    if replay_before != contract.canonical(dict(meter=meter.rows, run=owner.inspect(request["run_id"])["run"])):
        raise ValueError("outbox replay or acknowledgement consumed neural work or a reservation")
    storage_after = owner.storage_receipt(request["run_id"])
    if storage_before["retained_bytes"] - storage_after["retained_bytes"] != serialized_freed:
        raise ValueError("outbox storage reclamation differs from actual serialized bytes")
    result = run_to_end(controller, evidence)
    private_torch_save(Path(args.output) / "RESUMED_STATES.pt", result)
    view = final_view(controller)
    output_bytes = logical_emission_bytes(result["emissions"])
    if (totals(meter.rows) != SUFFIX or output_bytes != contract.RESUME_SUFFIX_COST[3]
            or registry.raw_attempts != {k: 0 for k in contract.KINDS}
            or registry.raw_returns != {k: 0 for k in contract.KINDS}
            or registry.parameter_digests() != parameters
            or not torch.equal(args.rng_before, torch.get_rng_state())):
        raise ValueError("fresh physical work, absent raw access, parameters or RNG differs")
    report = dict(schema="hepta.shared-capture-fresh-resume.v1", passed=True, pid=os.getpid(),
        parent_pid=request["parent_pid"], raw_files_absent=missing, deny_raw=True,
        raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns, owner=view,
        restored_frontiers=[{k: row[k] for k in asdict(controller.joint.frontier)} for row in restored["processes"]],
        controller=semantic_control(controller.joint.control), meter=meter.rows,
        actual_suffix_emission_bytes=output_bytes,
        owner_operations_after_restore=view["run"]["used_operations"] - restored["run"]["used_operations"],
        admission_observations=meter.admission_observations, replays=replays,
        reclaimed_serialized_outbox_bytes=serialized_freed, storage_before=storage_before,
        storage_after_replay=storage_after, negatives=negatives, native_invocations=0,
        parameters_unchanged=True, global_rng_unchanged=True,
        private_result=identity(Path(args.output) / "RESUMED_STATES.pt"))
    write_json(Path(args.output) / "RESUME_RESULT.json", report)
    meter.close()
    return report
