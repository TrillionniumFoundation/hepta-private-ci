"""Original references, normal joint execution and a real fresh-process recovery."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from joint_state_v1.joint_owner import JointOwner
from qualification_helpers import private_torch_save
from state_codec import clone_tree, tree_digest
from video_forward_owner_v1.forward_meter import ForwardMeter

from . import capture_contract as contract
from .context_contract import validate_prepared_context
from .shared_capture_registry import SharedCaptureRegistry
from .functional_capture import SharedCaptureJoint, objective
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, CRASH_ROUND, FULL, PREFIX, SUFFIX, RAW_FILES, WEIGHT_FILES,
    accounting, final_view, identity, logical_emission_bytes, models, run_to_end, same_tree,
    semantic_control, sha, tensor_error, totals, write_json)
from .qualification_negatives import final_cases, initial_cases


def partial(output, stage, value, evidence):
    row = dict(stage=stage, value=value)
    raw = contract.canonical(row) + b"\n"
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("bounded partial qualification record")
    with os.fdopen(os.open(output / "RESULTS.partial.jsonl",
            os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    evidence.completed.append(dict(stage=stage, persisted=True))


def child(args, mode, output, request_path, request_hash, inputs, evidence):
    command = [sys.executable, "-B", str(Path(__file__).with_name("qualify_shared_capture.py")),
        "--mode", mode, "--repo", str(args.repo), "--inputs", str(inputs),
        "--input-manifest-sha256", args.input_manifest_sha256,
        "--output", str(output), "--shared-output", str(args.output),
        "--request", str(request_path), "--request-sha256", request_hash,
        "--source-freeze", str(args.source_freeze), "--freeze-sha256", args.freeze_sha256]
    remaining = min(60.0, args.deadline - time.monotonic())
    if remaining <= 0:
        raise TimeoutError("fixed complete qualification deadline reached")
    record = dict(command=command, pid=None, exit_code=None, timed_out=False, wall_seconds=None)
    evidence.extra.setdefault("child_runs", {})[mode] = record
    started = time.monotonic()
    with (Path(args.output) / (mode + ".stdout.log")).open("xb") as out, (Path(args.output) / (mode + ".stderr.log")).open("xb") as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
        record["pid"] = process.pid
        try:
            record["exit_code"] = process.wait(timeout=remaining)
        except BaseException as error:
            record["timed_out"] = isinstance(error, (TimeoutError, subprocess.TimeoutExpired))
            record["exception"] = dict(type=type(error).__name__, error=str(error)[:512])
            if process.poll() is None:
                process.kill()
            record["exit_code"] = process.wait(timeout=5.0)
            raise
        finally:
            record["wall_seconds"] = time.monotonic() - started
            # This metadata writer is guarded: it must not hide a child timeout.
            try:
                write_json(Path(args.output) / ("CHILD_" + mode + ".json"), record)
            except BaseException as error:
                record["receipt_error"] = dict(type=type(error).__name__, error=str(error)[:512])
    if "receipt_error" in record:
        raise ValueError("child metadata could not be retained")
    return record


def checked_json(path, maximum=2 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded original child result required")
    return json.loads(path.read_bytes())


def copy_fresh_weights(args, destination):
    destination.mkdir(parents=True, mode=0o700)
    identities = {}
    for name in WEIGHT_FILES:
        source = Path(args.inputs) / name
        if source.is_symlink() or not source.is_file() or source.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("bounded frozen model or context metadata required")
        raw = source.read_bytes()
        with os.fdopen(os.open(destination / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
            handle.write(raw)
        expected = dict(bytes=len(raw), sha256=sha(raw))
        if identity(destination / name) != expected:
            raise ValueError("fresh model input copy changed")
        identities[name] = expected
    if set(p.name for p in destination.iterdir()) != set(WEIGHT_FILES) or any(
            (destination / name).exists() for name in RAW_FILES):
        raise ValueError("fresh worker must contain exactly the nine non-raw artifacts")
    return identities


@torch.no_grad()
def original_image_reference(model, value):
    image = model(value, trace=True)
    return dict(initial_states=[(image["states"][2*i].clone(), image["states"][2*i+1].clone())
        for i in range(2)], reconstruction=image["reconstruction"].clone())


@torch.no_grad()
def original_video_reference(model, value):
    state = model.initialize(value)
    initial = clone_tree(state)
    outputs = []
    for index in range(4):
        prediction = model.predict(state)
        outputs.append(prediction.clone())
        if index < 3:
            state = model.advance(state, prediction)
    return dict(initial=initial, prediction=torch.stack(outputs, 1), final=clone_tree(state))


def full(args, evidence):
    output = Path(args.output)
    registry = SharedCaptureRegistry(args.repo, args.inputs, args.input_manifest_sha256)
    evidence.registry = registry
    # Recheck actual raw-view derivation; only the already bound four past frames are opened.
    validate_prepared_context(registry.read("video.context.u8"), registry.read("image.derived.u8"), registry.context)
    evidence.extra["context_validation"] = dict(raw_view_reads=2, future_target_reads=0,
        context_digest=registry.context["context_digest"], input_manifest_sha256=registry.manifest_sha256)
    parameters = registry.parameter_digests()
    reference_meter = ForwardMeter(models(registry))
    evidence.meter, evidence.stage = reference_meter, "direct_references"
    evidence.extra["reference_meter"] = reference_meter.rows
    try:
        inputs = {kind: registry.raw_input(kind) for kind in contract.KINDS}
        image_reference = original_image_reference(registry.image, inputs["image"])
        private_torch_save(output / "IMAGE_REFERENCE.pt", image_reference)
        partial(output, "image_reference_saved", identity(output / "IMAGE_REFERENCE.pt"), evidence)
        video_reference = original_video_reference(registry.video.model, inputs["video"])
        private_torch_save(output / "VIDEO_REFERENCE.pt", video_reference)
        partial(output, "video_reference_saved", identity(output / "VIDEO_REFERENCE.pt"), evidence)
        reference_counts = json.loads(contract.canonical(reference_meter.rows))
        if totals(reference_counts) != FULL:
            raise ValueError("original references did not execute exactly one complete two-view path")
    finally:
        reference_meter.close()
    owner = JointOwner.create(output / "normal.sqlite")
    evidence.owner, evidence.run_ids = owner, ["normal"]
    controller = SharedCaptureJoint.create(owner, "normal", registry)
    evidence.controller = controller
    meter = AdmissionMeter(registry, controller)
    evidence.meter = meter
    evidence.extra["normal_meter"] = meter.rows
    try:
        controller.setup()
        negatives = initial_cases(controller, registry, meter, output, evidence)
        actual = run_to_end(controller, evidence, save_initial=True)
        private_torch_save(output / "NORMAL_STATES.pt", actual)
        partial(output, "normal_states_saved", identity(output / "NORMAL_STATES.pt"), evidence)
        view = final_view(controller)
        reference_errors = dict(
            image_initial=tensor_error(image_reference["initial_states"], actual["initial"]["image"]["states"]),
            image_output=tensor_error(image_reference["reconstruction"], actual["payloads"]["image"]["history"][0]),
            video_initial=tensor_error(video_reference["initial"], actual["initial"]["video"]["state"]),
            video_final=tensor_error(video_reference["final"], actual["payloads"]["video"]["state"]),
            video_outputs=tensor_error(video_reference["prediction"], torch.stack(actual["payloads"]["video"]["history"], 1)))
        actual_bytes = logical_emission_bytes(actual["emissions"])
        if (max(reference_errors.values()) > 1e-6 or totals(meter.rows) != FULL
                or actual_bytes != contract.FULL_PHYSICAL_COST[3]
                or registry.raw_attempts != {k: 2 for k in contract.KINDS}
                or registry.raw_returns != registry.raw_attempts):
            raise ValueError("actual joint outputs, states or resource counts differ from original references")
        image_output = actual["payloads"]["image"]["history"][0]
        descriptive = dict(image_current_view_mse=float((image_output.double()-inputs["image"].double()).square().mean()),
            source_copy_current_view_mse=float((inputs["image"].double()-inputs["image"].double()).square().mean()),
            copy_neural_calls=0,copy_additional_dense_macs=0,source_view_ood_for_fashion_model=True,
            target="same derived frame3 image; no future video target",quality_pass_gate=False,
            video_prediction_quality=None,semantic_alignment_score=None)
        negatives += final_cases(controller, registry, meter, output, evidence)
        normal = dict(owner=view, controller=semantic_control(controller.joint.control), meter=meter.rows,
            admission_observations=meter.admission_observations, negatives=negatives,
            source_direct_reference_errors=reference_errors, source_direct_tolerance=1e-6,
            actual_committed_emission_bytes=actual_bytes, descriptive_only=descriptive,
            raw_attempts=dict(registry.raw_attempts), raw_returns=dict(registry.raw_returns))
        write_json(output / "NORMAL_RESULT.json", normal)
        partial(output, "normal_checked", normal, evidence)
    finally:
        meter.close()
    evidence.stage = "prepare_fresh_processes"
    request = dict(schema="hepta.shared-capture-resume-request.v1",
        owner_path=str(output / "crash-resume.sqlite"), run_id="crash-resume", parent_pid=os.getpid(),
        model_generation=registry.generation, objective_digest=contract.digest(objective(registry)),
        resource_digest=registry.resource_digest, source_freeze_sha256=args.freeze_sha256,
        input_manifest_sha256=args.input_manifest_sha256,
        input_digests=dict(registry.manifest["input_tensor_digests"]),
        context_digest=registry.context["context_digest"], crash_round=CRASH_ROUND, native_invocations=0)
    request_path = output / "RESUME_REQUEST.json"
    request_identity = write_json(request_path, request)
    evidence.readers.append(("crash_resume_owner", lambda: JointOwner(request["owner_path"]).inspect("crash-resume")))
    crash_output, resume_output = output / "crash", output / "resume"
    crash_run = child(args, "crash", crash_output, request_path, request_identity["sha256"], args.inputs, evidence)
    partial(output, "crash_process_exit", crash_run, evidence)
    if crash_run["exit_code"] != CRASH_CODE:
        raise ValueError("child did not reach the actual post-commit pre-return crash")
    boundary = checked_json(crash_output / "CRASH_BOUNDARY.json")
    evidence.extra["crash_child"] = {k: boundary[k] for k in ("pid", "meter", "admission_observations", "raw_attempts", "raw_returns")}
    if (boundary["bridge_returned"] is not False or boundary["tensor_snapshot_written"] is not False
            or boundary["local_controller_round"] != 1 or boundary["committed_controller"]["round"] != 2
            or boundary["committed_controller"]["progress"] != [2, 2]
            or boundary["owner"]["run"]["used_operations"] != 7 or totals(boundary["meter"]) != PREFIX
            or list(crash_output.rglob("*.pt"))):
        raise ValueError("crash evidence is not the declared committed-state-only frontier")
    fresh_inputs = output / "fresh_inputs"
    fresh_files = copy_fresh_weights(args, fresh_inputs)
    resume_run = child(args, "resume", resume_output, request_path, request_identity["sha256"], fresh_inputs, evidence)
    partial(output, "resume_process_exit", resume_run, evidence)
    if resume_run["exit_code"] != 0:
        raise ValueError("fresh worker failed; original DB and all failure evidence remain")
    resumed = checked_json(resume_output / "RESUME_RESULT.json")
    evidence.extra["resume_child"] = {k: resumed[k] for k in ("pid", "meter", "admission_observations", "raw_attempts", "raw_returns")}
    private_path = resume_output / "RESUMED_STATES.pt"
    if (private_path.is_symlink() or not 0 < private_path.stat().st_size <= 4 * 1024 * 1024
            or identity(private_path) != resumed["private_result"]):
        raise ValueError("fresh private Tensor artifact identity")
    recovered = clone_tree(torch.load(io.BytesIO(private_path.read_bytes()), weights_only=True, map_location="cpu"))
    same_payloads = {k: same_tree(actual["payloads"][k], recovered["payloads"][k]) for k in contract.KINDS}
    same_controller = semantic_control(actual["controller"]) == semantic_control(recovered["controller"])
    normal_emissions = [row for row in actual["emissions"] if row["round"] >= CRASH_ROUND]
    equal_emissions = same_tree(normal_emissions, recovered["emissions"])
    if (not all(same_payloads.values()) or not same_controller or not equal_emissions
            or accounting(normal["owner"]) != accounting(resumed["owner"]) or totals(resumed["meter"]) != SUFFIX
            or resumed["passed"] is not True or sorted(resumed["raw_files_absent"]) != sorted(RAW_FILES)
            or resumed["raw_attempts"] != {k: 0 for k in contract.KINDS}
            or resumed["raw_returns"] != {k: 0 for k in contract.KINDS}
            or len({os.getpid(), boundary["pid"], resumed["pid"]}) != 3
            or any(row["epoch"] != 1 for row in resumed["restored_frontiers"])
            or resumed["actual_suffix_emission_bytes"] != contract.RESUME_SUFFIX_COST[3]
            or resumed["owner_operations_after_restore"] != 13 or resumed["native_invocations"] != 0):
        raise ValueError("fresh recovery differs from uninterrupted execution of the same capture")
    all_negatives = normal["negatives"] + resumed["negatives"]
    if len(all_negatives) != 20 or len({row["name"] for row in all_negatives}) != 20:
        raise ValueError("the twenty fixed rejections were not all retained")
    combined = {axis: totals(reference_counts)[axis] + totals(normal["meter"])[axis]
        + totals(boundary["meter"])[axis] + totals(resumed["meter"])[axis] for axis in FULL}
    if (combined != {axis: 3 * count for axis, count in FULL.items()}
            or registry.parameter_digests() != parameters
            or not torch.equal(args.rng_before, torch.get_rng_state())):
        raise ValueError("complete three-path physical work, parameters or global RNG differs")
    partial(output, "fresh_semantic_comparison", dict(payloads=same_payloads, controller=same_controller,
        emitted_suffix=equal_emissions, accounting=True, combined_physical_work=combined), evidence)
    return dict(schema="hepta.shared-capture-joint-qualification.v1", passed=True,
        parent_pid=os.getpid(), source_freeze_sha256=args.freeze_sha256,
        input_manifest_sha256=args.input_manifest_sha256, context=registry.context,
        model_generation=registry.generation, resource_digest=registry.resource_digest,
        objective=objective(registry), reference_meter=reference_counts, normal=normal,
        crash=boundary, resumed=resumed, child_runs=dict(crash=crash_run, resume=resume_run),
        fresh_nonraw_files=fresh_files, model_payloads_bitwise_equal=same_payloads,
        semantic_controller_equal=same_controller, emitted_suffix_bitwise_equal=equal_emissions,
        accounting_equal=True, model_state_digests={k: tree_digest(actual["payloads"][k]) for k in contract.KINDS},
        full_physical_paths=3, combined_physical_work=combined,
        original_logical_outputs_across_three_paths=3 * contract.FULL_PHYSICAL_COST[3],
        replays_are_not_new_output=True, rejections=all_negatives, rejection_count=20,
        context_validation_raw_view_reads=2, source_generation_raw_view_loads=6,
        global_rng_unchanged=True, parameters_unchanged=True, native_invocations=0, training_updates=0,
        source_direct_reference_tolerance=1e-6, normal_resume_tensor_equality="bitwise",
        controller_byte_identity_equal_claim=False, external_delivery_acknowledged=False,
        common_source_derived_context=True, independent_sensor_pair=False,
        same_time_output_claim=False, common_four_modal_semantic_context_claim=False,
        shared_semantic_training_claim=False, ndu_optimality_claim=False,
        original_quality_results_unchanged=True)
