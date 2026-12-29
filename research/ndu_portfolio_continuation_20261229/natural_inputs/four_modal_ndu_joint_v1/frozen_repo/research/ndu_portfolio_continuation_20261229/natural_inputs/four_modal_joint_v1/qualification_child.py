"""A real post-commit/pre-return exit and a fresh process using only the DB."""
from dataclasses import asdict
import os
from pathlib import Path
import time

import torch

from durable_real_forward_v1.durable_bridge import decode
from joint_state_v1.joint_owner import JointOwner
from qualification_helpers import private_torch_save
from state_codec import tree_digest

from . import four_contract as contract
from .four_registry import FourRegistry
from .functional_joint import FourFunctionalJoint
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, CRASH_ROUND, PREFIX, SUFFIX, RAW_FILES,
    accounting, final_view, identity, request_check, run_to_end, same_tree,
    semantic_control, totals, write_json)
from .qualification_negatives import stale_cases


def crash(args, evidence):
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    request = request_check(args, registry)
    parameters = registry.parameter_digests()
    owner = JointOwner.create(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    controller = FourFunctionalJoint.create(owner, request["run_id"], registry)
    evidence.controller = controller
    meter = AdmissionMeter(registry, controller)
    evidence.meter = meter
    controller.setup()
    original_complete = owner.complete_batch

    def exit_after_commit(batch_id, completions):
        frontiers = original_complete(batch_id, completions)
        if batch_id == "four-round-03":
            # The DB transaction has committed; JointForward has not received its return value.
            committed = decode(completions[0].payload)
            view = owner.inspect(request["run_id"])
            if (committed["round"] != CRASH_ROUND or committed["progress"] != [4, 2, 2, 4]
                    or controller.joint.control["round"] != 3 or controller.joint.pending is None
                    or owner.inspect_batch(request["run_id"], batch_id)["outcome"] != "committed"
                    or view["run"]["used_operations"] != 17 or totals(meter.rows) != PREFIX
                    or registry.raw_attempts != {k: 1 for k in contract.KINDS}
                    or registry.raw_returns != registry.raw_attempts
                    or registry.parameter_digests() != parameters
                    or not torch.equal(args.rng_before, torch.get_rng_state())):
                raise ValueError("the exact committed crash boundary was not reached")
            evidence.stage = "committed_before_bridge_return"
            boundary = dict(schema="hepta.four-functional-real-crash.v1", pid=os.getpid(),
                parent_pid=request["parent_pid"], exit_code=CRASH_CODE, batch_id=batch_id,
                bridge_returned=False, local_controller_round=controller.joint.control["round"],
                local_pending=True, committed_controller=semantic_control(committed), owner=view,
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
    for group, directory in (("old", args.three_inputs), ("video", args.video_inputs)):
        for name in RAW_FILES[group]:
            path = Path(directory) / name
            if path.exists() or path.is_symlink():
                raise ValueError("fresh resume must have no original raw input: " + name)
            missing.append(group + "/" + name)
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    request = request_check(args, registry)
    parameters = registry.parameter_digests()
    forbidden_raw = {kind: 0 for kind in contract.KINDS}
    evidence.extra["forbidden_raw_attempts"] = forbidden_raw
    def deny_raw(kind):
        forbidden_raw[kind] += 1
        raise ValueError("fresh resume attempted to reopen original raw input")
    registry.raw_input = deny_raw
    owner = JointOwner(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    previous = owner.inspect(request["run_id"])
    if previous["run"]["used_operations"] != 17 or any(row["epoch"] != 0 for row in previous["processes"]):
        raise ValueError("resume owner is not the original committed crash frontier")
    controller = FourFunctionalJoint.restore(owner, request["run_id"], registry)
    evidence.controller = controller
    restored = controller.observe()
    if (controller.joint.control["round"] != CRASH_ROUND
            or any(row["epoch"] != 1 for row in restored["processes"])
            or accounting(previous) != accounting(restored)):
        raise ValueError("all five members must fence together without charging or rolling back")
    meter = AdmissionMeter(registry, controller)
    evidence.meter = meter
    negatives = stale_cases(controller, registry, meter, Path(args.output), evidence, previous)
    replay_before = contract.canonical(dict(meter=meter.rows, run=restored["run"]))
    storage_before = owner.storage_receipt(request["run_id"])
    replays = []
    serialized_freed = 0
    for kind in ("text", "video"):
        operation = "four-round-03:" + kind
        member = controller.joint.members[kind]
        a = controller.joint.committed_emission(kind, operation)
        b = controller.joint.committed_emission(kind, operation)
        expected = member.payload["history"][-1]
        equal = int(a.item()) == expected if kind == "text" else torch.equal(a, expected)
        if (not same_tree(a, b) or not equal
                or (kind == "video" and a.untyped_storage().data_ptr() == expected.untyped_storage().data_ptr())):
            raise ValueError("committed crash output replay differs from restored model history")
        row = owner.read_committed(request["run_id"], operation, member.binding)
        serialized_freed += len(row["emission"])
        first = owner.acknowledge(request["run_id"], operation, member.binding, row["emission_digest"])
        second = owner.acknowledge(request["run_id"], operation, member.binding, row["emission_digest"])
        if first is not True or second is not False:
            raise ValueError("local outbox acknowledgement must be idempotent")
        replays.append(dict(kind=kind, operation_id=operation, tensor_digest=tree_digest(a),
            logical_bytes=a.numel() * a.element_size(), acknowledged_once=True, repeat_ack=False))
    if replay_before != contract.canonical(dict(meter=meter.rows, run=owner.inspect(request["run_id"])["run"])):
        raise ValueError("replay or acknowledgement consumed a neural call or another budget reservation")
    storage_after = owner.storage_receipt(request["run_id"])
    if storage_before["retained_bytes"] - storage_after["retained_bytes"] != serialized_freed:
        raise ValueError("outbox byte reclamation differs from its separate storage ledger")
    result = run_to_end(controller, evidence)
    private_torch_save(Path(args.output) / "RESUMED_STATES.pt", result)
    view = final_view(controller)
    if (totals(meter.rows) != SUFFIX or registry.raw_attempts != {k: 0 for k in contract.KINDS}
            or any(forbidden_raw.values()) or registry.parameter_digests() != parameters
            or not torch.equal(args.rng_before, torch.get_rng_state())):
        raise ValueError("fresh continuation physical work, raw access, parameters or global RNG differs")
    report = dict(schema="hepta.four-functional-fresh-resume.v1", passed=True, pid=os.getpid(),
        parent_pid=request["parent_pid"], raw_files_absent=missing, forbidden_raw_attempts=forbidden_raw,
        raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns, owner=view,
        restored_frontiers=[{k: row[k] for k in asdict(controller.joint.frontier)} for row in restored["processes"]],
        controller=semantic_control(controller.joint.control), meter=meter.rows,
        admission_observations=meter.admission_observations, replays=replays,
        reclaimed_serialized_outbox_bytes=serialized_freed, storage_before=storage_before,
        storage_after_replay=storage_after, negatives=negatives, native_invocations=0,
        parameters_unchanged=True, global_rng_unchanged=True,
        private_result=identity(Path(args.output) / "RESUMED_STATES.pt"))
    write_json(Path(args.output) / "RESUME_RESULT.json", report)
    meter.close()
    return report
