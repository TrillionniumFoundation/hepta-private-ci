"""Calls4 normal, actual first-WAIT crash/recovery, and paid setup failure."""
from dataclasses import asdict
import io
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from four_modal_joint_v1.four_registry import FourRegistry
from four_modal_joint_v1.qualification_full import copy_fresh_weights
from joint_state_v1.joint_owner import JointOwner
from state_codec import clone_tree

from .controller import FourModalNduTailCalls4Joint
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, RAW_FILES, accounting, checked_json, contract, final_report,
    identity, partial, plan_path, private_torch_save, run_to_end, same_tree, totals, write_json)
from .qualification_fault import failed_setup
from .qualification_inputs import fresh_runner
from .qualification_mutants import qualify_mutants
from .limited_contract import (PROFILE, HARD_LIMITS, EXPECTED_SERVICE_PROGRESS,
    EXPECTED_SERVICE_COST, EXPECTED_COMMITTED_CRASH_SLOT, EXPECTED_REMAINING_WAITS)


def child(args, mode, output, request, request_sha, three, video, boundary_sha=None):
    command = [sys.executable, "-B", str(Path(__file__).with_name("qualify_ndu_joint.py")),
        "--mode", mode, "--repo", str(args.repo), "--three-inputs", str(three), "--video-inputs", str(video),
        "--output", str(output), "--shared-output", str(args.output),
        "--request", str(request), "--request-sha256", request_sha,
        "--source-freeze", str(args.source_freeze), "--freeze-sha256", args.freeze_sha256,
        "--dependency-inputs", str(args.dependency_inputs),
        "--dependency-inputs-sha256", args.dependency_inputs_sha256]
    if boundary_sha is not None:
        command += ["--boundary-sha256", boundary_sha]
    remaining = min(60.0, args.deadline-time.monotonic())
    if remaining <= 0:
        raise TimeoutError("fixed complete qualification deadline")
    began = time.monotonic()
    record = dict(command=command, mode=mode, timeout_seconds=remaining, exit_code=None, timed_out=False)
    original_error = None
    try:
        with (Path(args.output)/(mode+".stdout.log")).open("xb") as out, (Path(args.output)/(mode+".stderr.log")).open("xb") as err:
            completed = subprocess.run(command, stdout=out, stderr=err, timeout=remaining, check=False)
        record["exit_code"] = completed.returncode
    except BaseException as error:
        original_error = error
        record["timed_out"] = isinstance(error, subprocess.TimeoutExpired)
        record["error"] = dict(type=type(error).__name__, message=str(error)[:512])
        # No partial child result is consumed. The qualified outer subreaper must
        # stop/reap the whole science tree before reading logs or the archive.
        raise
    finally:
        record["wall_seconds"] = time.monotonic()-began
        try:
            write_json(Path(args.output)/(mode.upper()+"_PROCESS_RECEIPT.json"), record)
        except BaseException as save_error:
            if original_error is None:
                raise
            print("child receipt write also failed: "+type(save_error).__name__, file=sys.stderr)
    return record


def full(args, evidence):
    output = Path(args.output)
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    pin, runner, prerequisites = fresh_runner(args, registry)
    parameters = registry.parameter_digests()
    owner = JointOwner.create(output/"normal.sqlite")
    evidence.owner, evidence.run_ids = owner, ["normal"]
    controller = FourModalNduTailCalls4Joint.create(owner, "normal", registry, pin)
    evidence.controller, evidence.runner = controller, runner
    meter = AdmissionMeter(registry, controller); evidence.meter = meter
    try:
        evidence.stage = "normal_setup"
        controller.setup(runner, output/"native_normal")
        path = plan_path(controller)
        write_json(output/"PLANNED_PATH.json", path)
        actual = run_to_end(controller, evidence)
        private_torch_save(output/"NORMAL_STATES.pt", actual)
        partial(output, "normal_private_preserved", identity(output/"NORMAL_STATES.pt"), evidence)
        normal = final_report(controller, meter, actual)
        normal.update(raw_attempts=dict(registry.raw_attempts), raw_returns=dict(registry.raw_returns),
                      native_launches=runner.calls)
        write_json(output/"NORMAL_RESULT.json", normal)
        expected_raw = {k:int(p > 0) for k,p in zip(contract.KINDS,controller.joint.control["progress"])}
        if (normal["total_committed_waits"] != 32
                or [r["slot"] for r in normal["wait_observations"]] != list(range(4, 36))
                or normal["segment"]["owner_operations_added"] != 44
                or len(normal["segment"]["service_actions"]) != 4
                or tuple(controller.joint.control["progress"]) != EXPECTED_SERVICE_PROGRESS
                or tuple(normal["physical_work"][a] for a in contract.AXES) != EXPECTED_SERVICE_COST
                or runner.calls != 1 or registry.raw_attempts != expected_raw or registry.raw_returns != expected_raw
                or registry.parameter_digests() != parameters or not torch.equal(args.rng_before, torch.get_rng_state())):
            raise ValueError("normal execution altered input count, weights or global RNG")
        mutants = qualify_mutants((output/"native_normal/stdout.tsv").read_bytes(), controller.graph,
            controller.input_raw, output/"decoder_mutants",
            lambda:dict(runner_calls=runner.calls, physical_meter=meter.rows,
                        owner=accounting(owner.inspect("normal"))))
        partial(output, "decoder_mutants", mutants, evidence)
        if not mutants["passed"] or len(mutants["records"]) != 16 or mutants["native_or_model_calls_added"] != 0:
            raise ValueError("sixteen fixed decoder rejections required")
    finally:
        meter.close()
    evidence.stage = "prepare_actual_crash"
    request = dict(schema="hepta.calls4-ndu-resume-request.v1", owner_path=str(output/"crash-resume.sqlite"),
        run_id="crash-resume", parent_pid=os.getpid(), model_generation=registry.generation,
        resource_digest=registry.resource_digest, source_freeze_sha256=args.freeze_sha256,
        dependency_inputs_sha256=args.dependency_inputs_sha256, native_identity=asdict(pin),
        boundary_rule="first_wait_committed_before_bridge_return", profile=PROFILE,
        hard_limits=list(HARD_LIMITS), committed_crash_slot=EXPECTED_COMMITTED_CRASH_SLOT,
        remaining_waits_after_crash=EXPECTED_REMAINING_WAITS, plan_digest=controller.joint.control["plan_digest"],
        input_digest=controller.input_digest, objective_digest=controller.joint.binding.objective_digest)
    request_path = output/"RESUME_REQUEST.json"
    request_identity = write_json(request_path, request)
    evidence.readers.append(("crash_resume_owner", lambda:JointOwner(request["owner_path"]).inspect("crash-resume")))
    crash_run = child(args, "crash", output/"crash", request_path, request_identity["sha256"],
                      args.three_inputs, args.video_inputs)
    partial(output, "crash_process_exit", crash_run, evidence)
    if crash_run["exit_code"] != CRASH_CODE:
        raise ValueError("child did not reach the actual committed/pre-return exit")
    boundary_path = output/"crash/CRASH_BOUNDARY.json"
    boundary = checked_json(boundary_path)
    evidence.extra["crash_actual"] = {k:boundary[k] for k in ("pid","meter","raw_attempts","native_launches")}
    if (boundary["planned_path"] != path or boundary["bridge_returned"] is not False
            or boundary["tensor_snapshot_written"] is not False or list((output/"crash").rglob("*.pt"))
            or boundary["local_controller_slot"] != path["crash_slot"]
            or boundary["committed_controller"]["slot"] != EXPECTED_COMMITTED_CRASH_SLOT
            or boundary["committed_controller"]["tail_mode"] is not True
            or boundary["committed_controller"]["tail_remaining"] != EXPECTED_REMAINING_WAITS
            or boundary["local_tail_mode"] is not False or boundary["local_tail_remaining"] != 0
            or boundary["owner"]["run"]["used_operations"] != 10
            or boundary["returned_frontier_count"] != 1
            or boundary["committed_payload_matches_submitted"] is not True):
        raise ValueError("actual crash does not match the predeclared state-only boundary")
    fresh = output/"fresh_inputs"
    fresh_files = copy_fresh_weights(args, fresh)
    resume_run = child(args, "resume", output/"resume", request_path, request_identity["sha256"],
                       fresh/"old", fresh/"video", identity(boundary_path)["sha256"])
    partial(output, "resume_process_exit", resume_run, evidence)
    if resume_run["exit_code"] != 0:
        raise ValueError("fresh continuation failed; retain all original artifacts")
    resumed = checked_json(output/"resume/RESUME_RESULT.json")
    evidence.extra["resume_actual"] = {k:resumed[k] for k in ("pid","meter","raw_attempts","native_launches")}
    private_path = output/"resume/RESUMED_STATES.pt"
    if private_path.is_symlink() or not 0 < private_path.stat().st_size <= 4*1024**2 or identity(private_path) != resumed["private_result"]:
        raise ValueError("fresh actual private tensor artifact identity")
    recovered = clone_tree(torch.load(io.BytesIO(private_path.read_bytes()), weights_only=True, map_location="cpu"))
    payload_equal = {k:same_tree(actual["payloads"][k], recovered["payloads"][k]) for k in contract.KINDS}
    from .qualification_common import semantic_control, semantic_frontiers
    control_equal = semantic_control(actual["controller"]) == semantic_control(recovered["controller"])
    emissions_equal = same_tree(actual["emissions"], recovered["emissions"])
    account_equal = accounting(normal["owner"]) == accounting(resumed["owner"])
    frontiers_equal = semantic_frontiers(normal["owner"]) == semantic_frontiers(resumed["owner"])
    combined = {axis:totals(boundary["meter"])[axis] + totals(resumed["meter"])[axis] for axis in contract.AXES[:3]}
    absent = sorted(group+"/"+name for group,names in RAW_FILES.items() for name in names)
    tail_restored = resumed["restore_observation"]["tail_mode"] is True
    comparison = dict(payloads_bitwise_equal=payload_equal, semantic_controller_equal=control_equal,
        emissions_bitwise_equal=emissions_equal, accounting_equal=account_equal,
        five_frontiers_equal_apart_from_epoch_and_controller_timing_digest=frontiers_equal,
        combined_crash_resume_physical_hooks=combined, tail_selected=path["tail_selected"],
        tail_mode_restored=tail_restored,
        first_wait_committed_before_exit75=boundary["committed_controller"]["slot"] == 5,
        resumed_waits_committed=resumed["restored_waits_committed"],
        resumed_model_hooks=totals(resumed["meter"]),
        resumed_owner_operations=resumed["segment"]["owner_operations_added"])
    partial(output, "two_actual_paths_comparison", comparison, evidence)
    if (not all(payload_equal.values()) or not control_equal or not emissions_equal or not account_equal
            or not frontiers_equal
            or combined != totals(normal["meter"]) or resumed["physical_work"] != normal["physical_work"]
            or resumed["passed"] is not True or sorted(resumed["raw_files_absent"]) != absent
            or resumed["native_launches"] != 0 or boundary["native_launches"] != 1
            or tail_restored is not True or path["tail_selected"] is not True
            or resumed["restored_waits_committed"] != 31
            or resumed["segment"]["owner_operations_added"] != 35
            or any(totals(resumed["meter"]).values())
            or any(resumed["observed_segment_work"].values())
            or resumed["wrong_objective_rejection"]["error"] is None
            or not resumed["wrong_objective_rejection"]["unchanged"]
            or tail_restored != path["tail_selected"]
            or len({os.getpid(), boundary["pid"], resumed["pid"]}) != 3
            or not boundary["parameters_unchanged"] or not boundary["global_rng_unchanged"]
            or not boundary["sources_unchanged"] or boundary["prerequisite_identities"] != prerequisites):
        raise ValueError("fresh actual continuation differs from the uninterrupted policy path")
    failure = failed_setup(args, registry, evidence)
    if registry.parameter_digests() != parameters or not torch.equal(args.rng_before, torch.get_rng_state()):
        raise ValueError("qualification changed frozen model parameters or global RNG")
    total_calls = normal["native_launches"] + boundary["native_launches"] + resumed["native_launches"] + failure["native_launches"]
    if total_calls != 3:
        raise ValueError("exactly three predeclared actual native launches")
    return dict(schema="hepta.four-modal-ndu-tail-calls4-qualification.v1",
        profile=PROFILE, hard_limits=list(HARD_LIMITS), actual_graph_counts=controller.graph["counts"],
        physical_state_map_size=len(controller.ids), padding_is_not_a_model_state=True,
        rejection_count=20, original_rejections_retained=19, new_objective_restore_rejections=1,
        execution_complete=True, core_functional_passed=True,
        tail_recovery_observed=tail_restored, coverage_complete=tail_restored,
        tail_recovery_coverage_missing=not tail_restored,
        source_freeze_sha256=args.freeze_sha256, dependency_inputs_sha256=args.dependency_inputs_sha256,
        actual_prerequisite_identities=prerequisites, native_identity=asdict(pin),
        model_generation=registry.generation, resource_digest=registry.resource_digest,
        objective=controller.objective, planned_path=path, normal=normal, crash=boundary, resumed=resumed,
        fresh_weight_files=fresh_files, child_runs=dict(crash=crash_run, resume=resume_run),
        comparison=comparison, failed_setup=failure, decoder_mutants=mutants,
        native_launches=total_calls, successful_native_launches=2, charged_failed_native_launches=1,
        actual_model_paths=2, actual_model_invocations=8,
        first_wait_crash_exit_code=CRASH_CODE, restored_waits=31,
        owner_operations_per_complete_path=45, owner_operations_before_crash=10,
        owner_operations_after_restore=35, combined_model_hooks={a:2*x for a,x in totals(normal["meter"]).items()},
        combined_logical_output_bytes=2*normal["logical_output_bytes"], training_updates=0,
        parameters_unchanged=True, global_rng_unchanged=True, new_quality_claim=False,
        common_semantic_context_claim=False, full_setup_value_audit_performed=False,
        all_modalities_executed_claim=False, model_outputs_private=True)
