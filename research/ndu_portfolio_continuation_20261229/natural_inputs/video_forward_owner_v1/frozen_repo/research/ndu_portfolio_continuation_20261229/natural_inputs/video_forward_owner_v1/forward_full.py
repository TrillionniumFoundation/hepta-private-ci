"""Source-direct, uninterrupted and actual-crash four-request comparisons."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from durable_state_v1.durable_owner import DurableOwner
from durable_real_forward_v1.durable_bridge import decode
from forward_common import (CRASH_CODE, FULL_COST, KINDS, OLD_WEIGHTS, PREFIX_COST,
    SUFFIX_COST, VIDEO_COST, VIDEO_RETAINED, VIDEO_WEIGHTS, causal_projection,
    bounded_partial_evidence, final_owner, identity, prefix, register, save_private, sha,
    suffix, totals, write_bytes, write_json)
from forward_meter import ForwardMeter
from forward_negatives import NegativeChecks, stop_new
from qualification_helpers import direct_reference, max_difference, reference_comparison
from state_codec import clone_tree, tree_digest


def child(args, mode, old_inputs, video_inputs, output, request_path, request_sha):
    entry = Path(__file__).with_name("qualify_video_forward.py")
    command = [sys.executable, "-B", str(entry), "--mode", mode, "--repo", args.repo,
        "--private-inputs", str(old_inputs), "--manifest-sha256", args.manifest_sha256,
        "--video-inputs", str(video_inputs), "--video-manifest-sha256", args.video_manifest_sha256,
        "--model-source-relative", args.model_source_relative, "--output", str(output),
        "--source-freeze", args.source_freeze, "--freeze-sha256", args.freeze_sha256,
        "--request", str(request_path), "--request-sha256", request_sha]
    start, timed_out = time.monotonic(), False
    stdout, stderr = output.parent/(mode+".stdout.log"), output.parent/(mode+".stderr.log")
    with stdout.open("xb") as out, stderr.open("xb") as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
        try:
            code = process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait(timeout=3)
    receipt = dict(command=command, pid=process.pid, exit_code=code, timed_out=timed_out,
        wall_seconds=time.monotonic()-start, stdout=identity(stdout), stderr=identity(stderr))
    write_json(output.parent/(mode.upper()+"_PROCESS_RECEIPT.json"), receipt)
    if code != (CRASH_CODE if mode == "crash" else 0) or timed_out:
        raise RuntimeError("fixed child outcome differs; original private state and logs retained")
    return receipt


def input_identities(args, stores):
    return dict(old={name:identity(Path(args.private_inputs)/name) for name in
        ("INPUT_MANIFEST.json", *sorted(stores.old.manifest["files"]))},
        video={name:identity(Path(args.video_inputs)/name) for name in
        ("VIDEO_INPUT_MANIFEST.json", *sorted(stores.video.manifest["files"]))})


def run(args, stores, output):
    private = output/"private_state_fixtures"
    private.mkdir(mode=0o700)
    owner, processes = None, {}
    meter = ForwardMeter(stores.models)
    raw_counts = dict(whole_loader_attempts=0)
    args.partial_evidence = lambda:bounded_partial_evidence("full", owner, "uninterrupted", meter,
        processes, raw_counts, dict(direct_reference_saved=(private/"DIRECT_REFERENCE.pt").exists(),
            actual_owner_path=str(private/"durable_owner.sqlite"),
            partial_artifact_error=getattr(args, "partial_artifact_error", None)))
    raw_counts["whole_loader_attempts"] += 1
    inputs = stores.raw_inputs()
    digests = {kind:tree_digest(value) for kind,value in inputs.items()}
    parameters_before, inputs_before = stores.parameters(), input_identities(args, stores)
    reference = direct_reference(stores.old, {kind:inputs[kind] for kind in KINDS[:3]})
    with torch.no_grad():
        frames, state = stores.video.model(inputs["video"], return_state=True)
    reference["video"] = dict(frames=clone_tree(frames), state=clone_tree(state))
    save_private(private/"DIRECT_REFERENCE.pt", reference)
    owner_path = private/"durable_owner.sqlite"
    owner = DurableOwner.create(owner_path)
    processes = register(owner, "uninterrupted", stores, digests)
    negatives = NegativeChecks(owner, "uninterrupted", meter)
    records = []
    try:
        negatives.before_initialize(processes["video"], inputs["video"])
        records, initial = prefix(processes, inputs)
        after_five = clone_tree(processes["text"].payload)
        negatives.after_prefix(processes["video"], inputs["video"])
        records += suffix(processes)
        payloads = {kind:process.payload for kind,process in processes.items()}
        save_private(private/"UNINTERRUPTED_PAYLOADS.pt", payloads)
        negatives.after_terminal(processes["video"])
    except BaseException:
        try:
            save_private(private/"PARTIAL_UNINTERRUPTED_PAYLOADS.pt",
                         {kind:process.payload for kind,process in processes.items()})
            write_json(output/"PARTIAL_UNINTERRUPTED.json", dict(owner=owner.inspect("uninterrupted"),
                physical_records={kind:process.physical_history for kind,process in processes.items()},
                measured_model_forwards=meter.rows, negative_cases=negatives.rows))
        except BaseException as artifact_error:
            args.partial_artifact_error = type(artifact_error).__name__+": "+str(artifact_error)[:512]
        raise
    old_reference = reference_comparison(reference, initial,
        {kind:processes[kind] for kind in KINDS[:3]}, after_five)
    video_payload = processes["video"].payload
    video_frames = torch.stack(video_payload["history"], 1)
    video_reference = dict(frames_max_abs=max_difference(reference["video"]["frames"], video_frames),
        neural_max_abs=max_difference(reference["video"]["state"]["neural"], video_payload["state"]["neural"]),
        last_max_abs=max_difference(reference["video"]["state"]["last"], video_payload["state"]["last"]),
        exact_output_digest=tree_digest(reference["video"]["frames"]) == tree_digest(video_frames),
        exact_final_state_digest=tree_digest(reference["video"]["state"]) == tree_digest(video_payload["state"]),
        tolerance=1e-6)
    video_reference["passed"] = (all(video_reference[name] <= 1e-6 for name in
        ("frames_max_abs", "neural_max_abs", "last_max_abs"))
        and video_reference["exact_output_digest"] and video_reference["exact_final_state_digest"])
    baseline_owner = final_owner(owner, "uninterrupted")
    stopped = stop_new(owner, stores, digests["video"], meter)
    meter.close()
    request = dict(schema="hepta.four-request-video-resume-request.v1", owner_path=str(owner_path),
        run_id="crash-resume", input_digests=digests, model_generations=stores.generations,
        objective_digest=stores.objective_digest, resource_profiles=stores.profiles,
        parent_pid=os.getpid(), source_freeze_sha256=args.freeze_sha256)
    request_path = private/"OWNER_REQUEST.json"
    request_identity = write_json(request_path, request)
    crashed = private/"crash_child"
    crash_process = child(args, "crash", args.private_inputs, args.video_inputs, crashed,
                          request_path, request_identity["sha256"])
    exit_record = json.loads((crashed/"COMMITTED_EXIT.json").read_bytes())
    if owner.inspect("crash-resume") != exit_record["owner"]:
        raise ValueError("actual exit receipt does not describe the committed owner")
    old_weights, video_weights = private/"resume_old_weights_only", private/"resume_video_weights_only"
    for directory in (old_weights, video_weights):
        directory.mkdir(mode=0o700)
    for group, source, destination, names in (
        ("old", Path(args.private_inputs), old_weights, OLD_WEIGHTS),
        ("video", Path(args.video_inputs), video_weights, VIDEO_WEIGHTS)):
        for name in names:
            copied = write_bytes(destination/name, (source/name).read_bytes())
            if copied != inputs_before[group][name]:
                raise ValueError("weights-only directory changed a frozen input identity")
    resumed = private/"resume_child"
    resume_process = child(args, "resume", old_weights, video_weights, resumed,
                           request_path, request_identity["sha256"])
    resume_report = json.loads((resumed/"QUALIFICATION.json").read_bytes())
    raw = (resumed/"FINAL_PAYLOADS.pt").read_bytes()
    if dict(bytes=len(raw), sha256=sha(raw)) != resume_report["final_payloads"]:
        raise ValueError("fresh process final state bytes changed")
    resumed_payloads = decode(raw)
    final_equal = {kind:tree_digest(payloads[kind]) == tree_digest(resumed_payloads[kind]) for kind in KINDS}
    resumed_owner = final_owner(owner, "crash-resume")
    observed = {axis:sum(row["observed_cost"][axis] for row in records) for axis in FULL_COST}
    video_records = [row for row in records if row["process_id"] == "video"]
    video_observed = {axis:sum(row["observed_cost"][axis] for row in video_records) for axis in FULL_COST}
    actual_totals = {axis:totals(meter.rows)[axis]+exit_record["measured_totals"][axis]
                    +resume_report["measured_totals"][axis] for axis in totals(meter.rows)}
    checks = dict(original_three_model_reference=old_reference["passed"],
        original_video_forward_reference=video_reference["passed"],
        all_44_observed_actions=len(records) == 44, complete_observed_cost=observed == FULL_COST,
        video_eight_action_cost=len(video_records) == 8 and video_observed == VIDEO_COST,
        video_retained_bytes=[r["retained_logical_tensor_bytes"] for r in video_records] == VIDEO_RETAINED,
        actual_forced_exit=crash_process["exit_code"] == CRASH_CODE,
        three_distinct_os_processes=len({os.getpid(),crash_process["pid"],resume_process["pid"]}) == 3,
        child_pids_match_receipts=crash_process["pid"] == exit_record["pid"]
            and resume_process["pid"] == resume_report["pid"],
        exit_after_commit_before_bridge_return=exit_record["complete_transaction_returned"]
            and exit_record["bridge_returned_to_caller"] is False,
        no_crash_tensor_snapshot=exit_record["no_manual_tensor_snapshot_written"]
            and not any(path.suffix == ".pt" for path in crashed.iterdir()),
        independent_resume_passed=resume_report["passed"],
        all_final_tensor_rng_history_equal=all(final_equal.values()),
        causal_88_events_each=len(causal_projection(baseline_owner)) == 88
            and len(causal_projection(resumed_owner)) == 88,
        full_causal_model_admission_order_equal=causal_projection(baseline_owner) == causal_projection(resumed_owner),
        reservation_projection_equal=owner.reservation_projection("uninterrupted")
            == owner.reservation_projection("crash-resume"),
        actual_crash_work=exit_record["measured_totals"] == {a:PREFIX_COST[a] for a in actual_totals},
        actual_resume_work=resume_report["measured_totals"] == {a:SUFFIX_COST[a] for a in actual_totals},
        exact_three_complete_forward_copies=actual_totals == {a:3*FULL_COST[a] for a in actual_totals},
        crash_rng_unchanged=exit_record["global_cpu_rng_unchanged"],
        crash_parameters_unchanged=exit_record["parameters_unchanged"],
        current_parameters_unchanged=stores.parameters() == parameters_before,
        fresh_parameters_identical=resume_report["parameter_digests"] == parameters_before,
        model_generations_identical=resume_report["model_generations"] == stores.generations,
        input_and_weight_bytes_unchanged=input_identities(args, stores) == inputs_before,
        fifteen_parent_rejections=len(negatives.rows) == 15,
        two_fresh_process_rejections=len(resume_report["negative_cases"]) == 2
            and all(resume_report["negative_cases"].values()),
        actual_new_stop_is_not_video_completion=stopped["passed"])
    return dict(schema="hepta.four-independent-video-forward-qualification.v1",
        passed=all(checks.values()), checks=checks, objective=stores.objective,
        objective_digest=stores.objective_digest, model_generations=stores.generations,
        resource_profiles=stores.profiles, source_freeze_sha256=args.freeze_sha256,
        original_three_reference=old_reference, original_video_reference=video_reference,
        selected_video=dict(seed=2993,step=400,previous_validation_selection_unchanged=True),
        final_state_equal=final_equal, fixed_successful_run_cost=FULL_COST, video_process_cost=VIDEO_COST,
        input_identities=inputs_before, input_tensor_digests=digests,
        measured_parent_model_forwards=meter.rows, measured_full_experiment_forwards=actual_totals,
        training_updates=0, semantic_quality_metrics_recomputed=False,
        uninterrupted_records=records, uninterrupted_owner=baseline_owner,
        parent_negative_cases=negatives.rows, actual_new_stop=stopped,
        crash_exit=exit_record, crash_process=crash_process, resume=resume_report,
        resume_process=resume_process, resumed_owner=resumed_owner,
        storage={run:owner.storage_receipt(run) for run in ("uninterrupted","crash-resume","new-video-stop")},
        private_actual_payloads_and_owner_retained=True, external_delivery_acknowledged=False,
        joint_controller_atomic_state_claim=False, four_modal_ndu_scheduler_claim=False)
