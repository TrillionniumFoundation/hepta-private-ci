"""Fixed post-commit exit and a fresh worker restoring all five members."""
from dataclasses import asdict
import os
from pathlib import Path
import time

import torch

from durable_real_forward_v1.durable_bridge import decode
from durable_state_v1.budget_types import BudgetError, Cost, Frontier
from four_modal_joint_v1.four_registry import FourRegistry
from joint_state_v1.joint_owner import JointOwner
from video_forward_owner_v1.forward_meter import ForwardMeter

from .controller import FourModalNduJoint
from .native import NativeRunner
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, RAW_FILES, accounting, checked_json, contract, final_report,
    identity, models, partial, physical_check, plan_path, private_torch_save,
    request_check, run_to_end, semantic_control, totals, write_json)
from .qualification_inputs import fresh_runner, prerequisite_inputs


def crash(args, evidence):
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    pin, runner, identities = fresh_runner(args, registry)
    evidence.runner = runner
    request = request_check(args, registry, pin)
    parameters = registry.parameter_digests()
    owner = JointOwner.create(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    controller = FourModalNduJoint.create(owner, request["run_id"], registry, pin)
    evidence.controller = controller
    meter = AdmissionMeter(registry, controller); evidence.meter = meter
    try:
        controller.setup(runner, Path(args.output) / "native")
        planned = plan_path(controller)
        write_json(Path(args.output) / "PLANNED_PATH.json", planned)
        if (controller.joint.control["plan_digest"] != request["plan_digest"]
                or controller.input_digest != request["input_digest"]
                or controller.joint.binding.objective_digest != request["objective_digest"]):
            raise ValueError("second actual setup differs from the first accepted complete policy")
        original_complete = owner.complete_batch
        boundary_id = "four-ndu-slot-" + str(planned["crash_slot"]).zfill(2)

        def exit_after_commit(batch_id, completions):
            frontiers = original_complete(batch_id, completions)
            if batch_id == boundary_id:
                committed = decode(completions[0].payload)
                view = owner.inspect(request["run_id"])
                evidence.stage = "committed_before_bridge_return"
                unchanged = args.verify_sources() == args.source_before
                actual_prerequisites = prerequisite_inputs(args, registry)[2]
                boundary = dict(schema="hepta.four-ndu-real-crash.v1", pid=os.getpid(),
                    parent_pid=request["parent_pid"], exit_code=CRASH_CODE, batch_id=batch_id,
                    crash_rule=planned["rule"], crash_slot=planned["crash_slot"],
                    planned_path=planned, bridge_returned=False, tensor_snapshot_written=False,
                    local_controller_slot=controller.joint.control["slot"],
                    local_pending=controller.joint.pending is not None,
                    actual_returned_frontiers=[asdict(f) for f in frontiers],
                    committed_controller=semantic_control(committed), owner=view,
                    meter=meter.rows, admission_observations=meter.admission_observations,
                    raw_attempts=dict(registry.raw_attempts), raw_returns=dict(registry.raw_returns),
                    native_launches=runner.calls, parameters_unchanged=registry.parameter_digests() == parameters,
                    global_rng_unchanged=torch.equal(args.rng_before, torch.get_rng_state()),
                    sources_unchanged=unchanged, prerequisite_identities=actual_prerequisites,
                    resources=args.resource_observation)
                write_json(Path(args.output) / "CRASH_BOUNDARY.json", boundary)
                write_json(Path(args.output) / "CRASH_EXCEPTION_CONTEXT.json", evidence.capture())
                progress = tuple(committed["progress"])
                expected_raw = {k:int(p > 0) for k,p in zip(contract.KINDS,progress)}
                if (committed["slot"] != planned["crash_slot"] + 1
                        or controller.joint.control["slot"] != planned["crash_slot"]
                        or controller.joint.pending is None
                        or owner.inspect_batch(request["run_id"], batch_id)["outcome"] != "committed"
                        or view["run"]["used_operations"] != 1 + committed["slot"] + sum(progress)
                        or registry.raw_attempts != expected_raw or registry.raw_returns != expected_raw
                        or bool(committed["tail_mode"]) != planned["tail_selected"]
                        or runner.calls != 1 or not boundary["parameters_unchanged"]
                        or not boundary["global_rng_unchanged"] or not unchanged
                        or actual_prerequisites != identities):
                    raise ValueError("the predeclared committed crash boundary was not reached")
                physical_check(meter, progress)
                os._exit(CRASH_CODE)
            return frontiers
        owner.complete_batch = exit_after_commit
        for _ in range(planned["crash_slot"] + 1):
            if time.monotonic() >= evidence.deadline:
                raise TimeoutError("fixed crash qualification deadline")
            controller.step()
        raise AssertionError("post-commit/pre-return exit did not occur")
    finally:
        meter.close()


def resume(args, evidence):
    missing = []
    for group, directory in (("old", args.three_inputs), ("video", args.video_inputs)):
        for name in RAW_FILES[group]:
            if (Path(directory) / name).exists() or (Path(directory) / name).is_symlink():
                raise ValueError("fresh continuation must have no original raw input")
            missing.append(group + "/" + name)
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    pin, _, identities, _ = prerequisite_inputs(args, registry)
    request = request_check(args, registry, pin)
    boundary_path = Path(args.shared_output) / "crash" / "CRASH_BOUNDARY.json"
    if identity(boundary_path)["sha256"] != args.boundary_sha256:
        raise ValueError("actual committed crash artifact identity")
    boundary = checked_json(boundary_path)
    parameters = registry.parameter_digests()
    forbidden = dict(raw={kind:0 for kind in contract.KINDS}, native=0)
    evidence.extra["forbidden_attempts"] = forbidden
    def deny_raw(kind):
        forbidden["raw"][kind] += 1
        raise ValueError("fresh continuation attempted raw access")
    def deny_native(self, *unused, **kwargs):
        forbidden["native"] += 1
        raise ValueError("fresh continuation attempted native replanning")
    registry.raw_input = deny_raw
    original_solve = NativeRunner.solve
    NativeRunner.solve = deny_native
    owner = JointOwner(request["owner_path"])
    evidence.owner, evidence.run_ids = owner, [request["run_id"]]
    meter = ForwardMeter(models(registry)); evidence.meter = meter
    try:
        previous = owner.inspect(request["run_id"])
        if previous != boundary["owner"] or boundary["native_launches"] != 1 or boundary["prerequisite_identities"] != identities:
            raise ValueError("fresh worker did not receive the original committed owner")
        controller = FourModalNduJoint.restore(owner, request["run_id"], registry, pin)
        evidence.controller = controller
        restored = controller.observe()
        old = {r["process_id"]:r for r in previous["processes"]}
        for row in restored["processes"]:
            original = old[row["process_id"]]
            if row != dict(original, epoch=original["epoch"]+1):
                raise ValueError("restore must only fence every current member")
        state = controller.joint.control
        if (accounting(previous) != accounting(restored) or any(totals(meter.rows).values())
                or state["slot"] != boundary["crash_slot"]+1
                or semantic_control(state) != boundary["committed_controller"]
                or state["plan_digest"] != request["plan_digest"]):
            raise ValueError("restore altered committed plan, budget, cursor or performed neural work")
        restored_control = semantic_control(state)
        restore_observation = dict(meter=meter.rows, frontiers=restored["processes"],
                                   tail_mode=state["tail_mode"], tail_remaining=state["tail_remaining"])
        meter.close()
        meter = AdmissionMeter(registry, controller); evidence.meter = meter
        before = contract.canonical(dict(owner=owner.inspect(request["run_id"]), meter=meter.rows, forbidden=forbidden))
        stale = Frontier(**boundary["actual_returned_frontiers"][0])
        rejection = None
        try:
            owner.admit_batch("stale-actual-controller", ((stale, "stale-actual-controller:controller", "wait", Cost()),))
        except BudgetError as error:
            rejection = dict(type=type(error).__name__, message=str(error)[:512])
        unchanged = before == contract.canonical(dict(owner=owner.inspect(request["run_id"]), meter=meter.rows, forbidden=forbidden))
        stale_record = dict(name="actual_prefence_controller_rejected", error=rejection, unchanged=unchanged)
        partial(args.output, "stale_actual_frontier", stale_record, evidence)
        if rejection is None or not unchanged:
            raise ValueError("stale actual coordinator obtained another reservation")
        actual = run_to_end(controller, evidence)
        private_torch_save(Path(args.output) / "RESUMED_STATES.pt", actual)
        partial(args.output, "resumed_private_preserved", identity(Path(args.output) / "RESUMED_STATES.pt"), evidence)
        result = final_report(controller, meter, actual, tuple(boundary["committed_controller"]["progress"]))
        if (registry.raw_attempts != {k:0 for k in contract.KINDS}
                or registry.raw_returns != registry.raw_attempts or any(forbidden["raw"].values())
                or forbidden["native"] or registry.parameter_digests() != parameters
                or not torch.equal(args.rng_before, torch.get_rng_state())):
            raise ValueError("fresh continuation used raw data, replanning, changed weights or global RNG")
        result.update(schema="hepta.four-ndu-fresh-resume.v1", passed=True, pid=os.getpid(),
            parent_pid=request["parent_pid"], raw_files_absent=missing, forbidden_attempts=forbidden,
            raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns, native_launches=0,
            restored_controller=restored_control, restore_observation=restore_observation,
            stale_rejection=stale_record, parameters_unchanged=True, global_rng_unchanged=True,
            private_result=identity(Path(args.output) / "RESUMED_STATES.pt"))
        write_json(Path(args.output) / "RESUME_RESULT.json", result)
        return result
    finally:
        NativeRunner.solve = original_solve
        meter.close()
