"""Three complete physical paths: direct reference, normal, and crash/resume."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from joint_state_v1.joint_owner import JointOwner
from qualification_helpers import direct_reference, private_torch_save, reference_comparison
from state_codec import clone_tree, tree_digest
from video_forward_owner_v1.forward_meter import ForwardMeter

from . import four_contract as contract
from .four_registry import FourRegistry, INPUT_DIGESTS
from .functional_joint import FourFunctionalJoint, objective
from .qualification_common import (
    AdmissionMeter, CRASH_CODE, CRASH_ROUND, FULL, PREFIX, SUFFIX, RAW_FILES, WEIGHT_FILES,
    accounting, final_view, identity, models, run_to_end, same_tree, semantic_control,
    sha, tensor_error, totals, write_json)
from .qualification_negatives import final_cases, initial_cases


def partial(output, stage, value, evidence):
    row = dict(stage=stage, value=value)
    with os.fdopen(os.open(output / "RESULTS.partial.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
        handle.write(contract.canonical(row) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    evidence.completed.append(dict(stage=stage, persisted=True))


def child(args, mode, output, request_path, request_hash, three_inputs, video_inputs):
    command = [sys.executable, "-B", str(Path(__file__).with_name("qualify_four_joint.py")),
        "--mode", mode, "--repo", str(args.repo), "--three-inputs", str(three_inputs),
        "--video-inputs", str(video_inputs), "--output", str(output), "--shared-output", str(args.output),
        "--request", str(request_path), "--request-sha256", request_hash,
        "--source-freeze", str(args.source_freeze), "--freeze-sha256", args.freeze_sha256]
    remaining = min(60.0, args.deadline - time.monotonic())
    if remaining <= 0:
        raise TimeoutError("fixed complete qualification deadline reached")
    started = time.monotonic()
    with (Path(args.output) / (mode + ".stdout.log")).open("xb") as out, (Path(args.output) / (mode + ".stderr.log")).open("xb") as err:
        result = subprocess.run(command, stdout=out, stderr=err, check=False, timeout=remaining)
    return dict(command=command, exit_code=result.returncode, wall_seconds=time.monotonic() - started)


def checked_json(path, maximum=2 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded original child result required")
    return json.loads(path.read_bytes())


def copy_fresh_weights(args, destination):
    identities = {}
    for group, original in (("old", args.three_inputs), ("video", args.video_inputs)):
        target = destination / group
        target.mkdir(parents=True, mode=0o700)
        for name in WEIGHT_FILES[group]:
            source = Path(original) / name
            if source.is_symlink() or not source.is_file() or source.stat().st_size > 4 * 1024 * 1024:
                raise ValueError("bounded frozen model input required")
            raw = source.read_bytes()
            with os.fdopen(os.open(target / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
                handle.write(raw)
            expected = dict(bytes=len(raw), sha256=sha(raw))
            if identity(target / name) != expected:
                raise ValueError("fresh model input copy changed")
            identities[group + "/" + name] = expected
        if any((target / name).exists() for name in RAW_FILES[group]):
            raise ValueError("raw data unexpectedly entered fresh worker inputs")
    return identities


@torch.no_grad()
def original_video_reference(model, context):
    state = model.initialize(context)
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
    registry = FourRegistry.from_paths(args.repo, args.three_inputs, args.video_inputs)
    evidence.registry = registry
    parameters = registry.parameter_digests()
    reference_meter = ForwardMeter(models(registry))
    evidence.meter, evidence.stage = reference_meter, "direct_references"
    evidence.extra["reference_meter"] = reference_meter.rows
    try:
        inputs = {kind: registry.raw_input(kind) for kind in contract.KINDS}
        old_reference = direct_reference(registry.three, inputs)
        private_torch_save(output / "OLD_REFERENCE.pt", old_reference)
        partial(output, "old_reference_saved", identity(output / "OLD_REFERENCE.pt"), evidence)
        video_reference = original_video_reference(registry.video.model, inputs["video"])
        private_torch_save(output / "VIDEO_REFERENCE.pt", video_reference)
        partial(output, "video_reference_saved", identity(output / "VIDEO_REFERENCE.pt"), evidence)
        reference_counts = json.loads(contract.canonical(reference_meter.rows))
        if totals(reference_counts) != FULL:
            raise ValueError("source-direct reference did not execute exactly one full four-model path")
    finally:
        reference_meter.close()
    owner = JointOwner.create(output / "normal.sqlite")
    evidence.owner, evidence.run_ids = owner, ["normal"]
    controller = FourFunctionalJoint.create(owner, "normal", registry)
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
        old_comparison = reference_comparison(old_reference, actual["initial"],
            {k: controller.joint.members[k] for k in ("text", "image", "speech")}, actual["after_five"])
        video_errors = dict(initial=tensor_error(video_reference["initial"], actual["initial"]["video"]["state"]),
            final=tensor_error(video_reference["final"], actual["payloads"]["video"]["state"]),
            outputs=tensor_error(video_reference["prediction"], torch.stack(actual["payloads"]["video"]["history"], 1)))
        if (not old_comparison["passed"] or max(video_errors.values()) > 1e-6 or totals(meter.rows) != FULL
                or registry.raw_attempts != {k: 2 for k in contract.KINDS}
                or registry.raw_returns != registry.raw_attempts):
            raise ValueError("normal joint tensors or counts differ from the original numerical paths")
        negatives += final_cases(controller, registry, meter, output, evidence)
        normal = dict(owner=view, controller=semantic_control(controller.joint.control), meter=meter.rows,
            admission_observations=meter.admission_observations, negatives=negatives,
            old_reference_comparison=old_comparison, video_reference_errors=video_errors, video_tolerance=1e-6,
            raw_attempts=dict(registry.raw_attempts), raw_returns=dict(registry.raw_returns))
        write_json(output / "NORMAL_RESULT.json", normal)
        partial(output, "normal_checked", normal, evidence)
    finally:
        meter.close()
    evidence.stage = "prepare_fresh_processes"
    request = dict(schema="hepta.four-functional-resume-request.v1", owner_path=str(output / "crash-resume.sqlite"),
        run_id="crash-resume", parent_pid=os.getpid(), model_generation=registry.generation,
        objective_digest=contract.digest(objective(registry)), resource_digest=registry.resource_digest,
        source_freeze_sha256=args.freeze_sha256, input_digests=INPUT_DIGESTS,
        crash_round=CRASH_ROUND, native_invocations=0)
    request_path = output / "RESUME_REQUEST.json"
    request_identity = write_json(request_path, request)
    evidence.readers.append(("crash_resume_owner", lambda: JointOwner(request["owner_path"]).inspect("crash-resume")))
    crash_output, resume_output = output / "crash", output / "resume"
    crash_run = child(args, "crash", crash_output, request_path, request_identity["sha256"], args.three_inputs, args.video_inputs)
    partial(output, "crash_process_exit", crash_run, evidence)
    if crash_run["exit_code"] != CRASH_CODE:
        raise ValueError("child did not reach the actual committed/pre-return crash boundary")
    boundary = checked_json(crash_output / "CRASH_BOUNDARY.json")
    evidence.extra["crash_child"] = {k: boundary[k] for k in ("pid", "meter", "admission_observations", "raw_attempts", "raw_returns")}
    if (boundary["bridge_returned"] is not False or boundary["tensor_snapshot_written"] is not False
            or boundary["local_controller_round"] != 3 or boundary["committed_controller"]["round"] != 4
            or boundary["committed_controller"]["progress"] != [4, 2, 2, 4]
            or boundary["owner"]["run"]["used_operations"] != 17 or totals(boundary["meter"]) != PREFIX
            or list(crash_output.rglob("*.pt"))):
        raise ValueError("crash evidence is not the intended committed-state-only boundary")
    fresh_inputs = output / "fresh_inputs"
    fresh_files = copy_fresh_weights(args, fresh_inputs)
    resume_run = child(args, "resume", resume_output, request_path, request_identity["sha256"],
                       fresh_inputs / "old", fresh_inputs / "video")
    partial(output, "resume_process_exit", resume_run, evidence)
    if resume_run["exit_code"] != 0:
        raise ValueError("fresh worker failed; original owner and failure evidence are retained")
    resumed = checked_json(resume_output / "RESUME_RESULT.json")
    evidence.extra["resume_child"] = {k: resumed[k] for k in ("pid", "meter", "admission_observations", "raw_attempts", "forbidden_raw_attempts")}
    private_path = resume_output / "RESUMED_STATES.pt"
    if (private_path.is_symlink() or not 0 < private_path.stat().st_size <= 4 * 1024 * 1024
            or identity(private_path) != resumed["private_result"]):
        raise ValueError("fresh actual tensor artifact identity")
    recovered = clone_tree(torch.load(io.BytesIO(private_path.read_bytes()), weights_only=True, map_location="cpu"))
    same_payloads = {k: same_tree(actual["payloads"][k], recovered["payloads"][k]) for k in contract.KINDS}
    same_controller = semantic_control(actual["controller"]) == semantic_control(recovered["controller"])
    normal_account, resume_account = accounting(normal["owner"]), accounting(resumed["owner"])
    expected_missing = sorted(group + "/" + name for group, names in RAW_FILES.items() for name in names)
    normal_emissions = [row for row in actual["emissions"] if row["round"] >= CRASH_ROUND]
    equal_emissions = same_tree(normal_emissions, recovered["emissions"])
    if (not all(same_payloads.values()) or not same_controller or not equal_emissions
            or normal_account != resume_account or totals(resumed["meter"]) != SUFFIX
            or resumed["passed"] is not True or sorted(resumed["raw_files_absent"]) != expected_missing
            or resumed["raw_attempts"] != {k: 0 for k in contract.KINDS}
            or resumed["forbidden_raw_attempts"] != {k: 0 for k in contract.KINDS}
            or len({os.getpid(), boundary["pid"], resumed["pid"]}) != 3
            or any(row["epoch"] != 1 for row in resumed["restored_frontiers"])
            or resumed["native_invocations"] != 0):
        raise ValueError("fresh-process reconstruction differs from the uninterrupted real process")
    all_negatives = normal["negatives"] + resumed["negatives"]
    if len(all_negatives) != 19 or len({row["name"] for row in all_negatives}) != 19:
        raise ValueError("the nineteen prespecified rejections were not all retained")
    combined = {axis: totals(reference_counts)[axis] + totals(normal["meter"])[axis]
                + totals(boundary["meter"])[axis] + totals(resumed["meter"])[axis] for axis in FULL}
    if (combined != {axis: 3 * count for axis, count in FULL.items()}
            or registry.parameter_digests() != parameters
            or not torch.equal(args.rng_before, torch.get_rng_state())):
        raise ValueError("complete scientific physical accounting, parameters or global RNG mismatch")
    partial(output, "fresh_semantic_comparison", dict(payloads=same_payloads, controller=same_controller,
        emitted_suffix=equal_emissions, accounting=True, combined_physical_work=combined), evidence)
    report = dict(schema="hepta.four-functional-joint-qualification.v1", passed=True,
        parent_pid=os.getpid(), source_freeze_sha256=args.freeze_sha256,
        model_generation=registry.generation, resource_digest=registry.resource_digest,
        objective=objective(registry), reference_meter=reference_counts, normal=normal,
        crash=boundary, resumed=resumed, child_runs=dict(crash=crash_run, resume=resume_run),
        fresh_weight_files=fresh_files, model_payloads_bitwise_equal=same_payloads,
        semantic_controller_equal=same_controller, emitted_suffix_bitwise_equal=equal_emissions,
        accounting_equal=True, model_state_digests={k: tree_digest(actual["payloads"][k]) for k in contract.KINDS},
        full_physical_paths=3, combined_physical_work=combined,
        total_original_logical_outputs_across_three_paths=3 * contract.FULL_PHYSICAL_COST[3],
        replays_are_not_new_output=True, rejections=all_negatives, rejection_count=19,
        global_rng_unchanged=True, parameters_unchanged=True, native_invocations=0, training_updates=0,
        source_direct_reference_tolerance=1e-6, normal_resume_tensor_equality="bitwise",
        controller_byte_identity_equal_claim=False, external_delivery_acknowledged=False,
        common_semantic_context_claim=False, ndu_optimality_claim=False,
        original_quality_results_unchanged=True)
    return report
