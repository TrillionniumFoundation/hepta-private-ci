"""One uninterrupted reference plus one real crash and fresh-PID continuation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import contract as prior
from durable_real_forward_v1.durable_bridge import decode
from joint_state_v1.joint_owner import JointOwner
from joint_real_forward_v1.ndu_contract import objective
from joint_real_forward_v1.ndu_controller import NDUController
from joint_real_forward_v1.qualification_common import (
    AdmissionMeter, CRASH_CODE, EXPECTED_TOTALS, FINAL_PROGRESS, MAC_BUDGET, MODEL_KINDS,
    NATIVE_SHA256, RAW_BY_KIND, WEIGHT_FILES, accounting_projection, identity,
    inspect_snapshots, meter_totals, remaining_input_kinds, resource_profile,
    semantic_control, sha, write_json, write_payloads)
from native_runner import NativeRunner
from state_codec import tree_digest


def child(args, mode, private_inputs, output, request_path, request_sha256):
    command = [sys.executable, '-B', str(Path(__file__).with_name('qualify_joint_real.py')),
        '--mode', mode, '--repo', args.repo, '--private-inputs', str(private_inputs),
        '--manifest-sha256', args.manifest_sha256, '--output', str(output),
        '--source-freeze', args.source_freeze, '--freeze-sha256', args.freeze_sha256,
        '--core-sha256', args.core_sha256, '--native', args.native,
        '--request', str(request_path), '--request-sha256', request_sha256]
    began, timed_out = time.monotonic(), False
    stdout, stderr = output.parent/(mode+'.stdout.log'), output.parent/(mode+'.stderr.log')
    with stdout.open('xb') as out, stderr.open('xb') as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
        try:
            code = process.wait(timeout=90)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait(timeout=3)
    record = dict(command=command, pid=process.pid, exit_code=code, timed_out=timed_out,
        wall_seconds=time.monotonic()-began, stdout=identity(stdout), stderr=identity(stderr))
    write_json(output.parent/(mode.upper()+'_PROCESS_RECEIPT.json'), record)
    if timed_out or code != (CRASH_CODE if mode == 'crash' else 0):
        raise ValueError('fixed child outcome failed; logs and state retained')
    return record


def run(args, store, output):
    evidence = args.failure_context
    raw_calls = {kind: 0 for kind in MODEL_KINDS}
    evidence.raw_counter = lambda: raw_calls
    private = output/'private_state_fixtures'
    private.mkdir(mode=0o700)
    normal_output = output/'uninterrupted'
    normal_output.mkdir(mode=0o700)
    evidence.whole_raw_calls += 1
    inputs = store.raw_inputs()
    def bound_input(kind):
        raw_calls[kind] += 1
        return inputs[kind]
    input_digests = {kind: tree_digest(value) for kind, value in inputs.items()}
    input_before = {name: identity(Path(args.private_inputs)/name) for name in
                    ('INPUT_MANIFEST.json', *sorted(store.manifest['files']))}
    parameters = store.parameter_digests()
    owner_path = private/'joint_owner.sqlite'
    owner = JointOwner.create(owner_path)
    evidence.owner, evidence.run_ids = owner, ['uninterrupted', 'crash-resume']
    meter = AdmissionMeter(store.models, owner, 'uninterrupted')
    evidence.meter = meter
    native = NativeRunner(args.native, NATIVE_SHA256)
    evidence.native = native
    controller = NDUController.create(owner, 'uninterrupted', store, input_digests,
                                      MAC_BUDGET, args.core_sha256, NATIVE_SHA256)
    evidence.controller = controller
    controller.setup(native, normal_output)
    if any(meter_totals(meter.rows).values()):
        raise ValueError('native setup called a future neural model')
    for _ in range(prior.HORIZON):
        controller.dispatch(bound_input)
    normal_owner = controller.finish()
    meter.close()
    normal_payloads = {kind: member.payload for kind, member in controller.joint.members.items()}
    write_payloads(private/'UNINTERRUPTED_PAYLOADS.pt', normal_payloads)
    normal_control = controller.joint.control
    request = dict(schema='hepta.joint-real-resume-request.v1', owner_path=str(owner_path),
        run_id='crash-resume', input_digests=input_digests, model_generation=store.generation,
        objective_digest=prior.digest(objective(MAC_BUDGET)),
        resource_profile_digest=prior.digest(resource_profile()), parent_pid=os.getpid(),
        source_digest=args.core_sha256, source_freeze_sha256=args.freeze_sha256,
        native_sha256=NATIVE_SHA256, mac_budget=MAC_BUDGET)
    request_path = private/'OWNER_REQUEST.json'
    request_raw = write_json(request_path, request)
    crashed = private/'crash_child'
    crash_process = child(args, 'crash', args.private_inputs, crashed, request_path, sha(request_raw))
    committed = json.loads((crashed/'COMMITTED_EXIT.json').read_bytes())
    crash_view = owner.inspect('crash-resume')
    if committed['owner'] != crash_view:
        raise ValueError('committed crash receipt differs from the actual owner')
    snapshots = inspect_snapshots(owner, 'crash-resume')
    if (tree_digest(snapshots['controller']) != tree_digest(committed['control'])
            or any(tree_digest(snapshots[k]) != committed['model_states'][k] for k in MODEL_KINDS)):
        raise ValueError('actual committed snapshots differ from the exit receipt')
    needed = remaining_input_kinds(snapshots['controller'])
    if 'text' in needed:
        raise ValueError('remaining plan would reread the initialized text input')
    fresh_inputs = private/'resume_inputs'
    fresh_inputs.mkdir(mode=0o700)
    selected_files = [*WEIGHT_FILES, *(name for kind in needed for name in RAW_BY_KIND[kind])]
    for name in selected_files:
        raw = (Path(args.private_inputs)/name).read_bytes()
        with (fresh_inputs/name).open('xb') as handle:
            handle.write(raw)
        if identity(fresh_inputs/name) != input_before[name]:
            raise ValueError('fresh-process input subset differs from frozen bytes')
    resumed = private/'resume_child'
    resume_process = child(args, 'resume', fresh_inputs, resumed, request_path, sha(request_raw))
    resume = json.loads((resumed/'QUALIFICATION.json').read_bytes())
    raw = (resumed/'FINAL_PAYLOADS.pt').read_bytes()
    if dict(bytes=len(raw), sha256=sha(raw)) != resume['final_payloads']:
        raise ValueError('fresh-process actual payload file identity differs')
    resumed_payloads = decode(raw)
    final_snapshots = inspect_snapshots(owner, 'crash-resume')
    final_view = owner.inspect('crash-resume')
    final_equal = {kind: tree_digest(normal_payloads[kind]) == tree_digest(resumed_payloads[kind])
                   == tree_digest(final_snapshots[kind]) == resume['final_state_digests'][kind]
                   for kind in MODEL_KINDS}
    normal_totals = meter_totals(meter.rows)
    recovered_totals = {axis: committed['measured_totals'][axis]+resume['measured_totals'][axis]
                        for axis in EXPECTED_TOTALS}
    complete_totals = {axis: normal_totals[axis]+recovered_totals[axis] for axis in EXPECTED_TOTALS}
    input_after = {name: identity(Path(args.private_inputs)/name) for name in input_before}
    observations = (meter.admission_observations+committed['admission_observations']
                    +resume['admission_observations'])
    checks = dict(uninterrupted_progress=normal_control['progress'] == FINAL_PROGRESS,
        recovered_progress=resume['control']['progress'] == FINAL_PROGRESS,
        normal_physical_cost_exact=normal_totals == EXPECTED_TOTALS,
        crash_resume_combined_physical_cost_exact=recovered_totals == EXPECTED_TOTALS,
        experiment_cost_exact=complete_totals == {k: 2*v for k, v in EXPECTED_TOTALS.items()},
        all_neural_entries_jointly_admitted=len(observations) == complete_totals['neural_calls'],
        normal_native_once=native.calls == 1, crash_native_once=committed['native_calls'] == 1,
        resume_native_zero=resume['native_calls'] == 0,
        actual_exit_before_bridge_return=crash_process['exit_code'] == CRASH_CODE
            and committed['complete_transaction_returned'] and not committed['bridge_returned_to_caller'],
        three_independent_pids=len({os.getpid(), crash_process['pid'], resume_process['pid']}) == 3,
        child_pid_receipts_match=crash_process['pid'] == committed['pid'] and resume_process['pid'] == resume['pid'],
        resume_passed=resume['passed'], semantic_tensor_rng_history_equal=all(final_equal.values()),
        joint_controller_restored_exact=resume['initial_control_digest'] == tree_digest(committed['control']),
        final_control_matches_actual_database=tree_digest(final_snapshots['controller']) == tree_digest(resume['control']),
        final_semantic_policy_and_progress_equal=semantic_control(normal_control) == semantic_control(resume['control']),
        complete_accounting_equal=accounting_projection(normal_owner) == accounting_projection(final_view),
        new_owner_operation_count=normal_owner['run']['used_operations'] == final_view['run']['used_operations'] == 74,
        all_final_members_stopped=all(row['status'] == 'stopped' for row in final_view['processes']),
        crash_no_manual_tensor_snapshot=not committed['manual_tensor_snapshot_written']
            and not any(p.suffix == '.pt' for p in crashed.iterdir()),
        original_text_not_supplied=(fresh_inputs/'text.tokens.u8').exists() is False,
        crash_parameters_unchanged=committed['parameters_unchanged'],
        crash_global_rng_unchanged=committed['global_rng_unchanged'],
        all_parameter_states_equal=store.parameter_digests() == parameters == resume['parameter_digests'],
        all_original_inputs_unchanged=input_before == input_after)
    return dict(schema='hepta.joint-real-completion-qualification.v1', passed=all(checks.values()),
        checks=checks, objective=objective(MAC_BUDGET), source_freeze_sha256=args.freeze_sha256,
        core_sha256=args.core_sha256, resource_profile=resource_profile(), input_identities=input_before,
        measured_uninterrupted_model_forwards=meter.rows, measured_complete_model_forwards=complete_totals,
        native_invocations=2, training_updates=0, actual_tensor_state_equal=final_equal,
        normal_control=normal_control, normal_owner=normal_owner,
        normal_admission_observations=meter.admission_observations,
        crash=committed, crash_process=crash_process, resume=resume, resume_process=resume_process,
        resumed_owner=final_view, fresh_input_whitelist=selected_files,
        parent_audit_reads_database_snapshots=True, manual_snapshot_used_for_recovery=False,
        external_delivery_acknowledged=False, global_training_or_semantic_quality_claim=False)
