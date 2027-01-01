"""Compare original forward, uninterrupted durable forward, and actual crash resume."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import torch

from durable_state_v1.durable_owner import DurableOwner
from durable_real_forward_v1.durable_bridge import decode, resource_profile
from durable_real_forward_v1.qualification_common import (CRASH_CODE, EXPECTED_PREFIX,
    EXPECTED_SUFFIX, KINDS, LIMITS, OBJECTIVE, OBJECTIVE_DIGEST, WEIGHT_FILES,
    causal_projection, identity, meter_totals, owner_final, register, sha, write_json,
    write_payloads)
from model_store import CHECKPOINTS
from qualification_helpers import (GlobalMeter, direct_reference, prefix,
    reference_comparison, suffix)
from real_adapters import canonical_digest
from state_codec import clone_tree, tree_digest


def child(args, mode, private_inputs, output, request_path, request_sha256):
    entry = Path(__file__).with_name('qualify_real_durable.py')
    command = [sys.executable, '-B', str(entry), '--mode', mode, '--repo', args.repo,
        '--private-inputs', str(private_inputs), '--manifest-sha256', args.manifest_sha256,
        '--output', str(output), '--source-freeze', args.source_freeze,
        '--freeze-sha256', args.freeze_sha256, '--request', str(request_path),
        '--request-sha256', request_sha256]
    start = time.monotonic()
    timed_out = False
    outpath, errpath = output.parent/(mode+'.stdout.log'), output.parent/(mode+'.stderr.log')
    with outpath.open('xb') as out, errpath.open('xb') as err:
        process = subprocess.Popen(command, stdout=out, stderr=err)
        try:
            code = process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            code = process.wait(timeout=3)
    receipt = dict(command=command, pid=process.pid, exit_code=code, timed_out=timed_out,
        wall_seconds=time.monotonic()-start, stdout=identity(outpath), stderr=identity(errpath))
    write_json(output.parent/(mode.upper()+'_PROCESS_RECEIPT.json'), receipt)
    expected = CRASH_CODE if mode == 'crash' else 0
    if code != expected or timed_out:
        raise RuntimeError('fixed child outcome differs; original logs retained')
    return receipt


def run(args, store, output):
    private = output/'private_state_fixtures'
    private.mkdir(mode=0o700)
    inputs = store.raw_inputs()
    input_digests = {kind:tree_digest(value) for kind,value in inputs.items()}
    parameters_before = store.parameter_digests()
    input_before = {name:identity(Path(args.private_inputs)/name) for name in
                    ('INPUT_MANIFEST.json', *sorted(store.manifest['files']))}
    meter = GlobalMeter(store.models)
    reference = direct_reference(store, inputs)
    write_payloads(private/'DIRECT_REFERENCE.pt', reference)
    owner_path = private/'durable_owner.sqlite'
    owner = DurableOwner.create(owner_path)
    baseline = register(owner, 'uninterrupted', store, input_digests)
    records, initial = prefix(baseline, inputs)
    after_five = clone_tree(baseline['text'].payload)
    records += suffix(baseline)
    reference_result = reference_comparison(reference, initial, baseline, after_five)
    baseline_payloads = {kind:p.payload for kind,p in baseline.items()}
    write_payloads(private/'UNINTERRUPTED_PAYLOADS.pt', baseline_payloads)
    baseline_owner = owner_final(owner, 'uninterrupted')
    meter.close()
    request = dict(schema='hepta.durable-real-resume-request.v1', owner_path=str(owner_path),
        run_id='crash-resume', input_digests=input_digests, model_generation=store.generation,
        objective_digest=OBJECTIVE_DIGEST, resource_profile_digest=canonical_digest(resource_profile()),
        parent_pid=os.getpid(), source_freeze_sha256=args.freeze_sha256)
    request_path = private/'OWNER_REQUEST.json'
    request_raw = write_json(request_path, request)
    crashed = private/'crash_child'
    crash_process = child(args, 'crash', args.private_inputs, crashed, request_path, sha(request_raw))
    committed_exit = json.loads((crashed/'COMMITTED_EXIT.json').read_bytes())
    after_crash = owner.inspect('crash-resume')
    if after_crash != committed_exit['owner']:
        raise ValueError('exit receipt does not describe the committed owner')
    weights = private/'resume_weights_only'
    weights.mkdir(mode=0o700)
    for name in WEIGHT_FILES:
        raw = (Path(args.private_inputs)/name).read_bytes()
        with (weights/name).open('xb') as handle:
            handle.write(raw)
        if identity(weights/name) != input_before[name]:
            raise ValueError('weights-only directory changed input identity')
    resumed = private/'resume_child'
    resume_process = child(args, 'resume', weights, resumed, request_path, sha(request_raw))
    resume_report = json.loads((resumed/'QUALIFICATION.json').read_bytes())
    raw = (resumed/'FINAL_PAYLOADS.pt').read_bytes()
    if dict(bytes=len(raw),sha256=sha(raw)) != resume_report['final_payloads']:
        raise ValueError('independent final state identity')
    payloads = decode(raw)
    final_equal = {kind:tree_digest(baseline_payloads[kind]) == tree_digest(payloads[kind]) for kind in KINDS}
    resumed_owner = owner_final(owner, 'crash-resume')
    observed = {axis:sum(row['observed_cost'][axis] for row in records) for axis in asdict(LIMITS)}
    actual_totals = {axis:meter_totals(meter.rows)[axis]+committed_exit['measured_totals'][axis]
                    +resume_report['measured_totals'][axis] for axis in EXPECTED_PREFIX}
    expected_full = {axis:3*asdict(LIMITS)[axis] for axis in EXPECTED_PREFIX}
    input_after = {name:identity(Path(args.private_inputs)/name) for name in input_before}
    checks = dict(original_reference_fidelity=reference_result['passed'],
        actual_forced_exit=crash_process['exit_code'] == CRASH_CODE,
        independent_resume_passed=resume_report['passed'],
        three_different_os_processes=len({os.getpid(), crash_process['pid'], resume_process['pid']}) == 3,
        child_pids_match_receipts=crash_process['pid'] == committed_exit['pid']
            and resume_process['pid'] == resume_report['pid'],
        exit_after_commit_before_bridge_return=committed_exit['complete_transaction_returned']
            and committed_exit['bridge_returned_to_caller'] is False,
        no_manual_crash_snapshot=committed_exit['no_manual_tensor_snapshot_written']
            and not any(p.suffix == '.pt' for p in crashed.iterdir()),
        final_tensor_rng_history_equal=all(final_equal.values()),
        complete_causal_order_equal=causal_projection(baseline_owner) == causal_projection(resumed_owner),
        exactly_72_causal_events_each=len(causal_projection(baseline_owner)) == 72
            and len(causal_projection(resumed_owner)) == 72,
        reservation_projection_equal=owner.reservation_projection('uninterrupted')
            == owner.reservation_projection('crash-resume'),
        uninterrupted_cost_exact=observed == asdict(LIMITS),
        crash_actual_cost_exact=committed_exit['measured_totals'] == EXPECTED_PREFIX,
        crash_rng_unchanged=committed_exit['global_cpu_rng_unchanged'],
        crash_parameters_unchanged=committed_exit['parameters_unchanged'],
        resume_actual_cost_exact=resume_report['measured_totals'] == EXPECTED_SUFFIX,
        full_experiment_forward_cost_exact=actual_totals == expected_full,
        parameters_unchanged=store.parameter_digests() == parameters_before,
        fresh_parameters_identical=resume_report['parameter_digests'] == parameters_before,
        model_generation_identical=resume_report['model_generation'] == store.generation,
        input_and_weight_bytes_unchanged=input_before == input_after)
    return dict(schema='hepta.durable-real-forward-qualification.v1',passed=all(checks.values()),
        checks=checks, objective=OBJECTIVE, objective_digest=OBJECTIVE_DIGEST,
        resource_profile=resource_profile(), checkpoint_sha256=CHECKPOINTS,
        model_generation=store.generation, source_freeze_sha256=args.freeze_sha256,
        original_reference=reference_result, final_state_equal=final_equal,
        fixed_successful_run_cost=asdict(LIMITS), measured_parent_model_forwards=meter.rows,
        measured_full_experiment_forwards=actual_totals, training_updates=0,
        inputs=input_before, uninterrupted_records=records, uninterrupted_owner=baseline_owner,
        crash_exit=committed_exit, crash_process=crash_process,
        resume=resume_report, resume_process=resume_process, resumed_owner=resumed_owner,
        private_state_artifacts_retained=True, external_delivery_acknowledged=False,
        storage={run:owner.storage_receipt(run) for run in ('uninterrupted','crash-resume')})
