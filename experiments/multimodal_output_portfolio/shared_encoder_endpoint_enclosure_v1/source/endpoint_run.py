"""One fixed saved-data interval pass. No old solver, network, or FD import."""
import hashlib
import time

from enclosure.arithmetic import Work
from enclosure.model import evaluate_saved
from endpoint_binding import (base_bind, bind_case, bind_snapshots, exact_word,
                              input_map, read_original, result_row)
from endpoint_evidence import Evidence, parse
from endpoint_gain import all_comparisons, bounds
from endpoint_runtime import snapshot as runtime_snapshot


def source_snapshot(evidence, rows):
    result = []
    for row in rows:
        _, observed = evidence.read(row['path'], row, keep=False)
        result.append(observed)
    return result


def observational_membership(interval, observed, work):
    lo, hi = bounds(interval)
    point = exact_word(observed)
    work.hit('saved_observation_membership', lo, hi, point)
    return {'original_binary64': observed, 'original_exact_integer': str(point),
            'denominator_power_of_two': 160, 'strict_membership': lo <= point <= hi,
            'observed_minus_true_interval': {'lower_integer': str(point-hi),
                                            'upper_integer': str(point-lo),
                                            'denominator_power_of_two': 160}}


def run(root, began, deployed_rows):
    evidence = Evidence(root, began)
    result = {'schema': 'ndu.shared-endpoint.enclosure-actual.v1',
              'complete': False, 'counts': {'endpoint_binding_started': 0,
                  'interval_forward_attempts': 0, 'interval_forward_completed': 0,
                  'root_records_returned': 0, 'q_partial_intervals_returned': 0,
                  'z_partial_intervals_returned': 0, 'alpha_partial_intervals_returned': 0,
                  'saved_observation_comparisons_completed': 0,
                  'case_comparisons_completed': 0, 'split_comparisons_completed': 0,
                  'new_model_forward': 0, 'new_model_backward': 0,
                  'new_optimizer_steps': 0, 'new_control_solves': 0,
                  'new_root_searches': 0, 'old_menu_replays': 0},
              'case_results': [], 'source_before': [], 'source_after': [],
              'input_after': [], 'runtime_before': None, 'runtime_after': None,
              'work': None, 'first_error': None, 'late_errors': [],
              'frozen_menu_count': 40, 'original_source_scope_not_extended': True,
              'interval_scope': 'exact dyadic saved q/z/alpha and exact declared w/20 real target',
              'network_real_arithmetic_enclosure': False,
              'model_calibration_or_training_gain_claim': False}
    work = None
    menu = None
    runtime_declared = None
    public = None
    original_result = None
    gains = None
    endpoint_outputs = {}
    original_before = {}
    sources = {row['path'].removeprefix(root+'/'): row for row in deployed_rows}
    current_case = None
    try:
        result['source_before'] = source_snapshot(evidence, deployed_rows)
        evidence.write('SOURCE_BEFORE.json', result['source_before'])
        def deployed(name):
            data, _ = evidence.read(root+'/'+name, sources[name])
            return parse(data)
        menu = deployed('MENU.json')
        runtime_declared = deployed('RUNTIME_ALLOWLIST.json')
        index = deployed('COLLECTION_INDEX.original.json')
        public_copy = deployed('PUBLIC_INPUT.original.json')
        if menu['root'] != root:
            raise ValueError('fixed new output root')
        originals = input_map(menu)
        original_result, record = read_original(evidence, menu['result'])
        original_before[record['path']] = record
        raw_public, record = evidence.read(menu['public_input']['path'], menu['public_input'])
        original_before[record['path']] = record
        public = parse(raw_public)
        if public != public_copy:
            raise ValueError('deployed original PUBLIC_INPUT must equal actual old source bytes')
        binding = base_bind(menu, original_result, public, index)
        snapshots, records = bind_snapshots(menu, original_result, evidence, originals)
        for record in records:
            original_before[record['path']] = record
        binding['snapshots'] = snapshots
        binding['collection_index_sha256'] = menu['collection_index']['sha256']
        binding['original_result'] = menu['result']
        binding['all_numerical_endpoint_results'] = None
        result['input_binding'] = evidence.write('INPUT_BINDING.json', binding)
        result['runtime_before'] = runtime_snapshot(evidence, runtime_declared, deployed_rows)
        evidence.write('RUNTIME_BEFORE.json', result['runtime_before'])
        work = Work(seconds=480)
        work.started = began
        work.deadline = began+480
        for case in menu['cases']:
            evidence.tick()
            result['counts']['endpoint_binding_started'] += 1
            current_case = {'case': case, 'complete': False, 'interval_call_started': False,
                            'core_local_unreturned_root_records_available': False,
                            'first_error': None, 'work_before': work.report()}
            result['case_results'].append(current_case)
            try:
                row = result_row(case, original_result)
                solution, solve_record = read_original(evidence, originals[case['solve']['path']])
                partial, partial_record = read_original(evidence, originals[case['partial']['path']])
                original_before[solve_record['path']] = solve_record
                original_before[partial_record['path']] = partial_record
                current_case['binding'] = bind_case(case, row, solution, partial, public,
                                                     snapshots[case['snapshot_id']])
                current_case['input_reads'] = [solve_record, partial_record]
                current_case['attempt_file'] = evidence.write(case['attempt_output'], {
                    'schema': 'ndu.shared-endpoint.numeric-intent.v1',
                    'case': case, 'binding': current_case['binding'],
                    'work_before': work.report(), 'entry': 'enclosure.model.evaluate_saved',
                    'fixed_root_centers': 5, 'new_control_or_root_searches': 0,
                    'intent_is_not_completion': True})
                evidence.tick()
                current_case['interval_call_started'] = True
                result['counts']['interval_forward_attempts'] += 1
                forward, domain = evaluate_saved(solution, work)
                current_case['forward'] = forward
                current_case['core_local_unreturned_root_records_available'] = True
                result['counts']['interval_forward_completed'] += 1
                result['counts']['root_records_returned'] += len(forward['root_records'])
                result['counts']['q_partial_intervals_returned'] += 20
                result['counts']['z_partial_intervals_returned'] += 4
                result['counts']['alpha_partial_intervals_returned'] += 4
                current_case['root_record_order'] = menu['root_record_order']
                current_case['domain_intervals'] = {
                    'delta': domain['delta'].wire(), 'a': domain['a'].wire(),
                    'b': domain['b'].wire(), 'global_slope_lower': domain['c'].wire(),
                    'positive_risk_margins': [x.wire() for x in domain['margins']],
                    'alpha_length_max': domain['kappa'].wire()}
                original = solution['final']
                observed = {'value': observational_membership(forward['value'], original['value'], work),
                            'q': [], 'z': [], 'alpha': [],
                            'root_center_membership_is_not_an_independent_accuracy_test': True}
                for new_row, old_row in zip(forward['control_gradient'], original['gradient']):
                    observed['q'].extend(observational_membership(n, o, work) for n, o in zip(new_row, old_row))
                observed['z'] = [observational_membership(n, o, work) for n, o in
                                 zip(forward['initial_gradient'], original['initial_gradient'])]
                observed['alpha'] = [observational_membership(n, o, work) for n, o in
                                     zip(forward['alpha_gradient'], partial['correct_alpha_partial'])]
                current_case['original_observations'] = observed
                result['counts']['saved_observation_comparisons_completed'] += 29
                current_case['work_after'] = work.report()
                current_case['complete'] = True
                endpoint_outputs[case['id']] = forward
            except BaseException as error:
                current_case['first_error'] = evidence.failure(error, 'case:' + case['id'])
                current_case['work_after'] = work.report()
                evidence.finalization()
            current_case['result_file'] = evidence.write(case['result_output'], current_case)
            if not current_case['complete']:
                break
        all_complete = (len(result['case_results']) == 40 and
                        all(row['complete'] for row in result['case_results']) and
                        evidence.first_error is None)
        if all_complete:
            gains = all_comparisons(menu, endpoint_outputs, work, True)
            result['counts']['case_comparisons_completed'] = 80
            result['counts']['split_comparisons_completed'] = 40
        else:
            gains = all_comparisons(menu, endpoint_outputs, work, False)
        result['gains'] = evidence.write('GAIN_COMPARISONS.json', gains)
    except BaseException as error:
        evidence.failure(error, 'main')
    finally:
        evidence.finalization()
        if menu is not None:
            for declared in menu['inputs'] + [menu['public_input']]:
                try:
                    expected = original_before.get(declared['path'], declared)
                    _, observed = evidence.read(declared['path'], expected, keep=False)
                    result['input_after'].append(observed)
                except BaseException as error:
                    evidence.failure(error, 'input_after:' + declared['path'])
            try:
                evidence.write('INPUT_AFTER.json', {
                    'before': list(original_before.values()), 'after': result['input_after'],
                    'complete_before_count': len(original_before),
                    'complete_after_count': len(result['input_after']),
                    'scope': 'only actual successful named reads; absent before rows are not invented'})
            except BaseException as error:
                evidence.failure(error, 'input_after_output')
        if runtime_declared is not None and result['runtime_before'] is not None:
            try:
                result['runtime_after'] = runtime_snapshot(evidence, runtime_declared, deployed_rows)
                evidence.write('RUNTIME_AFTER.json', result['runtime_after'])
                if result['runtime_after']['files'] != result['runtime_before']['files']:
                    raise ValueError('current standard runtime file identities changed')
            except BaseException as error:
                evidence.failure(error, 'runtime_after')
        try:
            result['source_after'] = source_snapshot(evidence, deployed_rows)
            evidence.write('SOURCE_AFTER.json', result['source_after'])
            if result['source_after'] != result['source_before']:
                raise ValueError('deployed source identity changed')
        except BaseException as error:
            evidence.failure(error, 'source_after')
        if menu is not None and gains is None:
            try:
                gains = all_comparisons(menu, endpoint_outputs, work, False)
                result['gains'] = evidence.write('GAIN_COMPARISONS.json', gains)
            except BaseException as error:
                evidence.failure(error, 'unavailable_comparisons_output')
        result['work'] = None if work is None else work.report()
        result['unattempted_cases'] = ([] if menu is None else
                                      menu['cases'][len(result['case_results']):])
        result['elapsed_before_result_seconds'] = time.monotonic()-began
        result['complete'] = (evidence.first_error is None and len(result['case_results']) == 40
                              and all(row['complete'] for row in result['case_results'])
                              and len(original_before) == len(result['input_after']) == 102
                              and gains is not None and gains['complete'])
        try:
            evidence.write('IO_AUDIT.json', {
                'reads': evidence.read_records, 'outputs_before_this_write': list(evidence.output_records),
                'summary_before_this_write': evidence.summary(),
                'first_error': evidence.first_error, 'late_errors': evidence.late_errors})
        except BaseException as error:
            evidence.failure(error, 'io_audit_output')
        result['first_error'] = evidence.first_error
        result['late_errors'] = evidence.late_errors
        result['complete'] = result['complete'] and evidence.first_error is None
        result['io_before_result'] = evidence.summary()
        result['outputs_before_result'] = list(evidence.output_records)
        result['result_self_reference'] = 'RESULT snapshot excludes its own write; BOOTSTRAP final receipt owns its physical identity'
        result_pin = None
        try:
            result_pin = evidence.write('RESULT.json', result)
        except BaseException as error:
            evidence.failure(error, 'result_output')
    success = result['complete'] and evidence.first_error is None and result_pin is not None
    return {'complete': success, 'result': result_pin, 'first_error': evidence.first_error,
            'late_errors': evidence.late_errors, 'counts': result['counts'],
            'work': result['work'], 'io_after_result': evidence.summary(),
            'output_records': evidence.output_records}
