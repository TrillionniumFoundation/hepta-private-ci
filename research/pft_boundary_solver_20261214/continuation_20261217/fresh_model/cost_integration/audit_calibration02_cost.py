"""Read restored JSON evidence only; never import/run scientific workers."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
ACTUAL = ROOT / 'pft-confirmation-recovery02/actual_readback'
SOURCES, CHECKS = {}, {}


def read(path, expected=None):
    path = Path(path)
    raw = path.read_bytes()
    pin = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    SOURCES[str(path.relative_to(ROOT))] = pin
    if expected:
        check('source_sha256:' + str(path.relative_to(ROOT)), pin['sha256'] == expected)
    return json.loads(raw)


def check(name, condition):
    CHECKS[name] = bool(condition)


def same_number(name, a, b):
    check(name, math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12))


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_new(name, value):
    with (OUT / name).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def run():
    seal = read(ACTUAL / 'calibration_02/NEWTON_SELECTION_FROZEN.json',
        'f1d44942b532c4936800dd566568010751e2e55690913e4f12fc7378a7373965')
    receipt = read(ACTUAL / 'execution_02/EXECUTION_RECEIPT.json',
        '4de208770a614a0f85706b2333517cedc37411773c4d8351f3e7222b276f55b2')
    base = read(OUT / 'COST_BASELINE.json',
        '5edc3fde210e454ddb2d9e21256dbae66169e4750c3984c94d21d8f96112bef8')
    training = read(ROOT / 'pft-newton-target/NEWTON_TRAINING_FROZEN.json',
        '72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774')
    training_audit = read(ROOT / 'pft-newton-target/NEWTON_TRAINING_INDEPENDENT_AUDIT.json',
        'd76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3')
    qualification = read(ROOT / 'pft-newton-target/QUALIFICATION.json',
        '2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21')
    original = read(ROOT / 'pft-original-fit-recovery/original_fit/SELECTION_FROZEN.json',
        'b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8')
    plan = read(ROOT / 'pft-confirmation-recovery02/01_newton_calibration.recovery02.plan.json',
        '0b0d2f3d5ddda5ed7f3dbe19b3a2f0482e618a002f6322775aad06124f5aa0a5')
    unknown = read(OUT / 'ORIGINAL_CALIBRATION_ATTEMPT_UNKNOWN_COST.json',
        '58fbb0e3c6ac9d788b420856690c0f081b4348531abeffd2a809a961960f8c65')
    frozen = ROOT / 'pft-confirmation-workspace/NEWTON_CONFIRMATION_SOURCE_FREEZE.json'
    read(frozen, '42bef774bfcdc8e0f7fb01e65ed63ef4912507fb10139dd15e5ed385973a5467')
    check('terminal_success', receipt['successful'] and receipt['exit_code'] == 0
          and receipt['failure'] is None and receipt['process_started'])
    check('local_plan_equals_executed', receipt['plan'] == plan)
    check('local_plan_pin', receipt['plan_sha256'] == pin(ROOT / 'pft-confirmation-recovery02/01_newton_calibration.recovery02.plan.json')['sha256'])
    check('wrapper_and_scientific_inputs_unchanged', receipt['source_and_inputs_unchanged']
          and receipt['pins_before'] == receipt['pins_after'] == plan['immutable_inputs_sha256']
          and receipt['postcheck_errors'] == {})
    check('selection_source_freeze', seal['confirmation_source_manifest_sha256'] == pin(frozen)['sha256'])
    check('reported_selection_artifact', receipt['final_artifacts']['NEWTON_SELECTION_FROZEN.json']
          == dict(present=True, **pin(ACTUAL / 'calibration_02/NEWTON_SELECTION_FROZEN.json')))
    for name, record in receipt['logs'].items():
        path = ACTUAL / 'execution_02' / name
        SOURCES[str(path.relative_to(ROOT))] = pin(path)
        check('log:' + name, record == dict(present=True, **pin(path)))
    check('historical_training_costs_preserved', all(training[k] == v for k, v in seal['newton_training_costs_preserved'].items()))
    check('independent_audit_preserved', seal['independent_training_audit_preserved'] == training_audit)
    check('qualification_preserved', seal['newton_target_qualification_preserved'] == qualification)
    check('original_search_costs_preserved', seal['original_method_search_seconds_preserved'] == original['method_search_seconds'])
    same_number('failed_B_cost_preserved', seal['original_failed_B_search_seconds_preserved'], 701.2246339134872)
    check('no_final_in_this_process', seal['final_test_loaded_in_this_calibration_process'] is False
          and seal['original_final_results_read_in_this_calibration_process'] is False)
    check('no_new_scientific_backbone', seal['new_scientific_backbone_input_token_visits'] == 0
          and seal['new_full_backbone_scientific_forward_calls'] == 0)
    check('installed_gradient_remains_diagnostic', seal['installed_gradient_used_as_new_eligibility_gate'] is False)

    prior = {r['id']: r for r in training['records']}
    records, row_totals, batch_totals = [], 0, 0
    head_attempted_seconds = 0.0
    expected_stage_names = set()
    check('nine_distinct_candidates', len(seal['records']) == len({r['id'] for r in seal['records']}) == 9)
    for sealed in seal['records']:
        name = sealed['id']
        report = read(ACTUAL / 'calibration_02' / (name + '.json'), sealed['report_sha256'])
        check(name + ':sealed_report_exact', {k:v for k,v in sealed.items() if k != 'report_sha256'} == report)
        check(name + ':training_record_exact', report['training_record_preserved'] == prior[name]
              and report['training_report_sha256'] == prior[name]['report_sha256'])
        calls = report['all_actual_oracle_calls_after_calibration']
        check(name + ':counts', type(calls) is int and calls == prior[name]['all_actual_oracle_calls_so_far']
              + report['additional_independent_audit_evaluations'] + report['installed_objective_postcheck_attempts']
              and report['additional_independent_audit_evaluations'] == 1
              and report['installed_objective_postcheck_attempts'] == 1
              and report['remaining_reserved_installed_objective_postchecks'] == 0
              and calls <= 10000 and report['within_original_candidate_oracle_budget'])
        install = report['installation']
        check(name + ':parent_restored', install['parent_head_sha256']
              == install['restored_parent_head_sha256'] == original['model']['parent_head_sha256']
              and install['immutable_parameters_sha256'] == original['model']['immutable_parameters_sha256'])
        head_seconds = 0.0
        for role, rows, batches in [('adaptation',512,32), ('protection',128,8)]:
            stage_name = name + '_' + role
            expected_stage_names.add(stage_name)
            stage = seal['head_readout_work'][stage_name]
            check(stage_name + ':count', stage['attempted_rows'] == stage['completed_rows'] == rows
                  and stage['attempted_batches'] == stage['completed_batches'] == batches
                  and report['calibration'][role]['rows'] == rows)
            seconds = report['calibration'][role]['actual_head_seconds']
            check(stage_name + ':nested_timing', 0 <= seconds <= stage['attempted_seconds'])
            head_seconds += seconds
            head_attempted_seconds += stage['attempted_seconds']
            row_totals += stage['attempted_rows']
            batch_totals += stage['attempted_batches']
        component = (report['calibration_seconds'] + report['installed_diagnostic_seconds']
                     + install['installation_verification_seconds'] + install['restoration_verification_seconds'])
        check(name + ':candidate_nesting', 0 <= head_seconds <= report['calibration_seconds']
              and component <= report['calibration_candidate_seconds'])
        records.append(dict(id=name, eligible=report['eligible'],
            candidate_seconds=report['calibration_candidate_seconds'],
            calibration_seconds=report['calibration_seconds'], actual_head_seconds=head_seconds,
            installed_diagnostic_seconds=report['installed_diagnostic_seconds'],
            installation_verification_seconds=install['installation_verification_seconds'],
            restoration_verification_seconds=install['restoration_verification_seconds'],
            candidate_other_seconds=report['calibration_candidate_seconds']-component,
            known_candidate_oracle_calls_through_calibration=calls,
            unknown_prior_installed_ce_maximum=1,
            complete_history_candidate_oracle_upper_bound=calls+1,
            report_sha256=sealed['report_sha256']))
    check('all_head_stages_exact', set(seal['head_readout_work']) == expected_stage_names)
    sums = {key:sum(r[key] for r in records) for key in records[0]
            if key.endswith('_seconds')}
    same_number('candidate_seconds_sum', sums['candidate_seconds'], seal['newton_calibration_candidate_seconds'])
    loader = seal['loader_qualification_work']
    check('loader_qualification_count', loader['attempted_invocations'] == loader['completed_invocations'] == 1
          and loader['completed_probe_input_token_visits'] == 32
          and seal['model']['canonical_last_readout_parity']['input_token_visits'] == 32)
    worker = seal['total_newton_calibration_worker_seconds']
    shared = seal['shared_reconstruction_parent_oracle_and_cache_validation_seconds']
    load = seal['model']['load_hash_qualification_seconds']
    timing = dict(wrapper_seconds=receipt['wrapper_wall_seconds_through_receipt_construction'],
        precheck_seconds=receipt['precheck_seconds'], child_seconds=receipt['child_wall_seconds'],
        postcheck_seconds=receipt['postcheck_seconds'], worker_seconds=worker,
        shared_parent_cache_seconds=shared, loader_internal_seconds=load, **sums)
    timing['wrapper_other_seconds'] = timing['wrapper_seconds']-sum(timing[k] for k in ('precheck_seconds','child_seconds','postcheck_seconds'))
    timing['child_outside_worker_seconds'] = timing['child_seconds']-worker
    timing['worker_other_seconds'] = worker-shared-load-sums['candidate_seconds']
    timing['head_attempt_scope_seconds_nested_in_calibration'] = head_attempted_seconds
    check('nonnegative_nested_remainders', all(math.isfinite(v) and v >= 0 for v in timing.values()))

    recovery = ROOT / 'pft-confirmation-recovery02'
    fence_outer = read(recovery / 'DEPLOY_UNKNOWN_IDENTITY_FENCE_RECONCILIATION.json',
        'fd456bceb244aceb353d71323dbd81a3b8adf246c0c76a7cad5d438cb16d6831')
    fence = json.loads(fence_outer['content'][0]['text'])
    deploy = read(recovery / 'DEPLOYMENT_REQUEST.json')
    deploy_verified = read(recovery / 'NATIVE_DEPLOYMENT_READBACK_VERIFIED.json')
    check('metadata_deployment_retired_unknown', fence['historical_execution_outcome'] == 'unknown'
          and fence['future_original_launch_fenced'] and fence['original_request_must_not_be_replayed']
          and not fence['current_process_quiescence_verified']
          and deploy_verified['metadata_deploy_identity_retired'] == fence['job_id'])
    check('metadata_deployment_times_remain_unknown', deploy_verified['metadata_deploy_historical_wall_seconds'] is None
          and deploy_verified['metadata_deploy_historical_cpu_seconds'] is None)
    check('metadata_only_source_scope', deploy['args'][:2] == ['-B','-c']
          and "'scientific_stage_executed':False" in deploy['args'][2]
          and deploy_verified['metadata_deploy_scientific_work_source_bound'] == 0)
    unknown_deploy = dict(job_id=fence['job_id'], request_digest=fence['request_digest'],
        historical_execution_outcome='unknown', wall_seconds=None, cpu_seconds=None,
        observed_wall_upper_bound_seconds=None, scientific_work_source_bound=0,
        source_scope_basis='Full deployment -c source independently read: stdlib metadata decode, hash, create-only file write/readback; no model or child scientific execution.',
        command_source_sha256=hashlib.sha256(deploy['args'][2].encode()).hexdigest(),
        future_original_launch_fenced=fence['future_original_launch_fenced'],
        current_process_quiescence_verified=fence['current_process_quiescence_verified'],
        fence_does_not_prove_historical_nonexecution_or_zero_cost=True)
    known_calls = sum(r['known_candidate_oracle_calls_through_calibration'] for r in records)
    known_subtotal = base['covered_disjoint_recorded_windows']['sum_seconds']+timing['wrapper_seconds']
    history = dict(known_candidate_oracle_calls_through_calibration=known_calls,
        complete_history_candidate_oracle_range=[known_calls,known_calls+9],
        categories_have_unequal_cost=True, shared_parent_calibration_oracles_known=2,
        shared_parent_calibration_oracles_including_unknown_range=[2,4],
        calibration_head_rows_known=row_totals, calibration_head_batches_known=batch_totals,
        calibration_head_rows_including_unknown_range=[row_totals,row_totals+5760],
        calibration_head_batches_including_unknown_range=[batch_totals,batch_totals+360],
        known_successful_loader_probes_before_final_count=2,
        known_loader_probe_input_token_visits_before_final=64,
        loader_probe_input_token_visits_including_unknown_before_final_range=[64,96],
        current_stage_loader_probe_input_token_visits=32,
        current_stage_scientific_backbone_token_visits=0,
        cumulative_scientific_backbone_token_visits_before_finals=376832,
        final_scientific_token_budget_unchanged=1200512,
        complete_normal_pipeline_loader_probe_input_token_visits_plus_unknown_range=[128,160])
    check('actual_head_counts', row_totals == 5760 and batch_totals == 360)
    check('actual_candidate_oracle_counts', known_calls == 226)
    check('shared_parent_oracle_count', seal['shared_parent_oracle_objective_gradient_evaluations_separate'] == 2)
    for rel, expected in list(SOURCES.items()):
        check('source_unchanged:' + rel, pin(ROOT/rel) == expected)
    report = dict(schema='pft.calibration-recovery02-cost-audit.v1',
        scope='Metadata-only local independent accounting. No model, tensor cache, finaltest, remote job or Git operation.',
        passed=all(CHECKS.values()), checks=CHECKS, sources=SOURCES,
        selection=dict(chosen=seal['chosen'], eligible=sum(r['eligible'] for r in records),
            candidates=len(records), heldout_quality_observed_here=False,
            installed_gradient_diagnostic_only=True), timing_seconds=timing,
        child_cpu_seconds=dict(user=receipt['child_cpu_user_seconds'], system=receipt['child_cpu_system_seconds']),
        maximum_child_rss_kib=receipt['maximum_child_rss_kib'], candidate_rows=records,
        workload=history, original_failed_B_search_seconds_retained=701.2246339134872,
        original_unknown_calibration_attempt=unknown['historical_attempt'],
        original_unknown_calibration_wall_seconds=None,
        original_unknown_calibration_cpu_seconds=None,
        original_unknown_work_bounds=unknown['unknown_original_work_bounds'],
        unknown_metadata_deployment=unknown_deploy)
    report['covered_recorded_windows'] = dict(
        previous_four_window_seconds=base['covered_disjoint_recorded_windows']['sum_seconds'],
        new_disjoint_calibration_wrapper_seconds=timing['wrapper_seconds'],
        five_window_subtotal_seconds=known_subtotal, full_project_or_elapsed_total=False,
        missing_terms=['original unknown calibration wall/CPU','unknown metadata deployment wall/CPU',
            'unmeasured setup, prior research, host deployment and artifact readback/transfer',
            'wrapper receipt serialization/fsync after recorded timing','both final evaluations'])
    report['no_double_count_rules'] = [
        'Wrapper includes precheck, child, postcheck and its remainder.',
        'Child includes worker; worker includes shared reconstruction, loader, candidates and its remainder.',
        'Candidate includes calibration, installed diagnostic, install/restore and remainder.',
        'Head forward time is inside calibration; attempted scope includes head forward.',
        'Copied historical training, audit, qualification, B/D search and shared costs are not added again.',
        'CPU seconds are not wall seconds; scientific, loader and head work are separate units.',
        'Unknown cost stays null; source-limited work bounds are not measured execution or measured time.']
    report['exact_project_cost_or_end_to_end_speed_claim_allowed'] = False
    write_new('CALIBRATION_RECOVERY02_COST_AUDIT.json', report)
    with (OUT / 'CALIBRATION_RECOVERY02_CANDIDATE_COSTS.csv').open('x',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0])); writer.writeheader(); writer.writerows(records)
    print(json.dumps(dict(passed=report['passed'], checks=len(CHECKS), failed=[k for k,v in CHECKS.items() if not v],
        source_count=len(SOURCES), timing_seconds=timing, workload=history,
        five_window_subtotal_seconds=known_subtotal), ensure_ascii=False,indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(run())


