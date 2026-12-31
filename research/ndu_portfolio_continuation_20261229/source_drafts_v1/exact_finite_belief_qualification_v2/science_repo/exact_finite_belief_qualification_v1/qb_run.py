"""One fixed candidate pass, output seal, then independent integer checking."""
import json
import traceback
from .qb_limits import Budget, CASE_IDS
from .qb_cases import prepare, mutate_external_after_call
from .qb_wire import canonical, digest
from .qb_io import bounded_read
from .qb_checks import (result_view, source_preimages, plain, positive, rejection, aggregate)
from .qb_admission import core_modules


def failure(error, original_tb, work=None, request_sha=None):
    # Caller captures the primary before entering this diagnostic-only function.
    return {'type': type(error).__name__, 'message': str(error)[:1024],
        'code': getattr(error, 'code', None), 'work': work,
        'request_sha256': request_sha,
        'traceback': ''.join(traceback.format_exception(type(error), error, original_tb))[-8192:]}


def save_primary(evidence, relative, value, secondary):
    try:
        return evidence.json(relative, value, final=True)
    except BaseException as error:
        try:
            secondary.append({'stage': 'failure-retention', 'type': type(error).__name__,
                              'message': str(error)[:512]})
        except BaseException:
            pass
        return None


def observe_exception(case, error, original_tb, is_contract, evidence, state, secondary):
    record = None
    expected = False
    diagnostic_failed = False
    try:
        if is_contract:
            expected = case['id'].startswith('R') and error.code == case['declaration']['code']
            kind = 'EXPECTED_REJECTION' if expected else 'UNEXPECTED_REJECTION'
            detail = failure(error, original_tb, dict(error.work), error.request_sha256)
        else:
            kind = 'UNEXPECTED_EXCEPTION'
            detail = failure(error, original_tb)
        record = {'case_id': case['id'], 'kind': kind,
                  'input': case['input'], 'error': detail}
        state['current_observation'] = record
    except BaseException as diagnostic_error:
        diagnostic_failed = True
        try:
            secondary.append({'stage': 'candidate_exception_diagnostic',
                              'type': type(diagnostic_error).__name__})
        except BaseException:
            pass
    if not expected or diagnostic_failed:
        try:
            if record is None:
                record = {'case_id': case['id'], 'kind': 'DIAGNOSTIC_UNAVAILABLE',
                          'primary_type': type(error).__name__, 'input': case['input']}
                state['current_observation'] = record
            save_primary(evidence, 'cases/' + case['id'] + '/UNEXPECTED.json', record, secondary)
        except BaseException as retention_error:
            try:
                secondary.append({'stage': 'candidate_exception_record',
                                  'type': type(retention_error).__name__})
            except BaseException:
                pass
        raise error.with_traceback(original_tb)
    return record


def run(source_root, source_rows, evidence, clock, state, secondary):
    budget = Budget(clock)
    state['budget'] = budget
    state['stage'] = 'fixed_inputs'
    plan_path = source_root / 'core_basis/MANUAL_CASE_PLAN_V1.json'
    clock.check()
    plan_bytes = bounded_read(plan_path, evidence.retention_errors)
    plan = json.loads(plan_bytes)
    plan_sha = source_rows['core_basis/MANUAL_CASE_PLAN_V1.json']['sha256']
    budget.require(digest(plan_bytes, budget) == plan_sha, 'MANUAL_PLAN_IDENTITY')
    cases, input_seal = prepare(plan, plan_sha, evidence, budget)
    state['input_seal'] = input_seal
    state['stage'] = 'core_module_admission'
    clock.check()
    core, contract, admission = core_modules(source_root, source_rows)
    evidence.json('CORE_MODULE_ADMISSION.json', {'modules': admission, 'update_calls': 0,
        'input_seal_sha256': input_seal['sha256']})
    results = []
    candidate_rows = []
    for case in cases:
        case_id = case['id']
        state.update(stage='candidate_update', current_case=case_id)
        record = None
        budget.charge('update_calls')
        try:
            result = core.update(case['request'])
        except contract.BeliefContractError as error:
            original_tb = error.__traceback__
            record = observe_exception(case, error, original_tb, True,
                                       evidence, state, secondary)
        except BaseException as error:
            original_tb = error.__traceback__
            record = observe_exception(case, error, original_tb, False,
                                       evidence, state, secondary)
        else:
            budget.require(case_id.startswith('P'), 'NEGATIVE_RETURNED_SUCCESS')
            budget.require(type(result) is core.BeliefResult, 'NOMINAL_RESULT_TYPE')
            budget.require(type(result.input_record) is bytes and type(result.result_record) is bytes,
                           'IMMUTABLE_CORE_RECORDS')
            view = result_view(result, budget)
            if case_id == 'P07':
                before = canonical(view, budget)
                mutation = mutate_external_after_call(case, evidence, budget)
                after = canonical(result_view(result, budget), budget)
                budget.require(before == after, 'P07_RESULT_DETACHED')
                state['p07_mutation'] = mutation
            raw_input = evidence.put('cases/' + case_id + '/CORE_INPUT.json', result.input_record)
            raw_result = evidence.put('cases/' + case_id + '/CORE_RESULT.json', result.result_record)
            record = {'case_id': case_id, 'kind': 'RESULT', 'input': case['input'],
                'view': view, 'core_input': raw_input, 'core_result': raw_result}
            state['current_observation'] = record
        row = evidence.json('cases/' + case_id + '/CANDIDATE.json', record)
        record['candidate_identity'] = row
        candidate_rows.append(row)
        if record['kind'] == 'RESULT':
            candidate_rows.extend([record['core_input'], record['core_result']])
        evidence.append({'ordinal': len(results), 'case_id': case_id,
            'kind': record['kind'], 'candidate': row, 'input': case['input'],
            'update_calls_completed': budget.values['update_calls']})
        results.append(record)
        state['durable_candidate_results'] = len(results)
        state['current_observation'] = None
    clock.check()
    budget.require(tuple(r['case_id'] for r in results) == CASE_IDS, 'ALL_28_CANDIDATES')
    candidate_rows.append(evidence.identities['CANDIDATE_PARTIAL.jsonl'])
    output_seal = evidence.seal('CANDIDATE_OUTPUT_SEAL.json', candidate_rows,
        'ALL_CANDIDATE_OUTPUTS_BEFORE_INDEPENDENT_REFERENCE', budget.values['update_calls'])
    state['output_seal'] = output_seal
    checks = []
    for case, record in zip(cases, results):
        state.update(stage='postseal_reference', current_case=case['id'])
        clock.check()
        stored = json.loads(evidence.read(record['candidate_identity']))
        envelope = json.loads(evidence.read(case['input']))
        source_preimages(envelope, budget)
        if stored['kind'] == 'RESULT':
            request = plain(envelope['request_typed'], budget)
            row = positive(case['id'], case['declaration'], request, stored['view'],
                evidence.read(stored['core_input']), evidence.read(stored['core_result']), budget)
        else:
            row = rejection(case['id'], case['declaration'], stored, envelope, budget)
        evidence.json('cases/' + case['id'] + '/REFERENCE_CHECK.json',
            dict(row, output_seal_sha256=output_seal['sha256']))
        checks.append(row)
        state['durable_reference_results'] = len(checks)
    state.update(stage='aggregate_gates', current_case=None)
    totals = aggregate(checks, budget)
    budget.require(budget.values['update_calls'] == 28, 'EXACT_UPDATE_CALLS')
    budget.require(budget.values['reference_cases'] == 8, 'EXACT_REFERENCE_CASES')
    budget.require(sum(r['kind'] == 'EXPECTED_REJECTION' for r in results) == 20,
                   'EXACT_20_REJECTIONS')
    clock.check()
    return {'schema': 'hepta.exact-finite-belief.qualification.v1', 'passed': True,
        'scope': 'EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY', 'case_count': 28,
        'functional_or_contract_results': 8, 'expected_rejections': 20,
        'update_calls': 28, 'independent_integer_cases': 8,
        'input_seal': input_seal, 'candidate_output_seal': output_seal,
        'case_checks': checks, 'aggregate_core_work': totals,
        'qualification_work': budget.snapshot(), 'core_modules': admission,
        'natural_kernel_error': None, 'learned_prior_error': None,
        'calibration_coverage': None, 'physical_cost': None, 'integer_limb_work': None,
        'actual_encoder_connected': False, 'critic_evaluated': False,
        'model_calls': 0, 'native_calls': 0, 'numerical_root_calls': 0,
        'weight_updates': 0, 'extra_update_calls_for_P07': 0}
