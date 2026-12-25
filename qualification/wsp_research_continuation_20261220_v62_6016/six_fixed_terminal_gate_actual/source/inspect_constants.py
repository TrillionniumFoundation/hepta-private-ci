"""Unique bounded six-row saved-score gate. Integer words; no forward or solver."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import time
import types

KEY = 'wsp601614-six-root-fixed-terminal-gate-20261221-v1'
MIB = 1048576


def need(ok, text):
    if not ok:
        raise ValueError(text)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bootstrap(item, module_name):
    p = Path(item['path'])
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), 'real pinned source origin')
    raw = p.read_bytes()
    need(pin(raw) == {k: item[k] for k in ('bytes','sha256')}, 'full source pin')
    module = types.ModuleType(module_name)
    module.__file__ = str(p)
    sys.modules[module_name] = module
    exec(compile(raw, str(p), 'exec'), module.__dict__)
    return module


def main():
    need(len(sys.argv) == 4, 'exact protocol, SHA and output')
    protocol_path = Path(sys.argv[1])
    raw = protocol_path.read_bytes()
    need(len(raw) <= MIB and pin(raw)['sha256'] == sys.argv[2], 'whole protocol')
    protocol = json.loads(raw)
    output = Path(sys.argv[3])
    need(protocol['key'] == KEY and protocol['schema'] == 'six-fixed-terminal-gate-protocol-v1'
         and protocol['scientific_output'] == str(output) and output.is_dir(), 'frozen identity/output')
    runtime = bootstrap(protocol['sources']['runtime'], 'six_gate_runtime')
    pages = bootstrap(protocol['sources']['pages'], 'six_gate_pages')
    core = bootstrap(protocol['sources']['core'], 'six_gate_core')
    runtime.read_bound(protocol['worker'])
    need(protocol['sources']['core']['path'] == core.__file__, 'fixed core identity')
    store = pages.Store(output)
    errors, denials, results = [], [], []
    counts = {'world_JSON_decodes':0,'world_JSON_uncompressed_bytes':0,
              'saved_F64_word_reads':0,'finite_word_checks':0,'saved_score_descriptions':0,
              'saved_first_legal_calls':0,'saved_first_legal_comparisons':0,
              'terminal_target_states':0,'fixed_terminal_target_comparisons':0,
              'continuation_target_states_not_decided_by_this_gate':0,
              'selected_states_completed':0,'task_whole_file_reads':0,'task_whole_file_bytes':0}
    start_cpu, start_wall = time.process_time_ns(), time.monotonic_ns()
    observe = None
    fenv_calls = {}
    completed = False
    binding_completed = False
    def interrupt(signum, frame):
        raise TimeoutError('fixed six-row resource signal '+str(signum))
    def budget():
        need(time.process_time_ns()-start_cpu < 2000000000, 'two-second cooperative CPU cap')
    signal.signal(signal.SIGALRM, interrupt)
    signal.signal(signal.SIGXCPU, interrupt)
    signal.alarm(8)
    try:
        observe, fenv_calls = runtime.environment(protocol['runtime'])
        before = observe()
        source_paths = [protocol['worker']['path'], str(protocol_path)] + [x['path'] for x in protocol['sources'].values()]
        denials = runtime.install_audit([x['path'] for x in protocol['files']], output, source_paths)
        store.json('STARTED.json', {'key':KEY,'kind':'new fixed saved-word comparison','automatic_retry':False})
        store.json('RUNTIME_BEFORE.json', before)
        store.event({'stage':'bound_inputs_before_numeric_word_comparisons'})
        cache = {}
        for item in protocol['files']:
            budget()
            need(item['role'] not in cache, 'unique role')
            cache[item['role']] = runtime.read_bound(item)
            counts['task_whole_file_reads'] += 1
            counts['task_whole_file_bytes'] += len(cache[item['role']])
        root_parent = json.loads(cache['rootreach_parent'])
        root_result = json.loads(cache['rootreach_result'])
        root_entry = json.loads(cache['rootreach_entry'])
        identities = json.loads(cache['six_identities'])
        old_audit = json.loads(cache['original_input_audit'])
        e6_result = json.loads(cache['e6_result'])
        locators = json.loads(cache['original_locators'])['rows']
        restored = json.loads(cache['restoration_manifest'])
        artifacts = {x['path']:x for x in e6_result['fully_completed_artifacts']}
        need(len(artifacts) == len(e6_result['fully_completed_artifacts']), 'unique producer output paths')
        need(root_parent['overall_passed'] is True and root_parent['scientific_completed'] is True
             and root_parent['collection_complete'] is True and not root_parent['errors'], 'actual rootreach parent')
        need(root_result['scientific_completed'] is True and root_result['counts']['worlds'] == 177
             and not root_result['errors'] and not root_result['denied_events']
             and root_entry['scientific_completed'] is True and root_entry['entry_exit_code'] == 0
             and not root_entry['errors'] and not root_entry['runtime_denials'], 'actual rootreach complete')
        need({k:root_entry['result'][k] for k in ('bytes','sha256')} == pin(cache['rootreach_result']), 'entry RESULT pin')
        parent_outputs = {x['relative_path']:x for x in root_parent['retained_outputs']}
        need({k:parent_outputs['scientific/RESULT.json'][k] for k in ('bytes','sha256')}
             == pin(cache['rootreach_result']), 'parent retains actual RESULT')
        need({k:parent_outputs['scientific/ENTRY_RESULT.json'][k] for k in ('bytes','sha256')}
             == pin(cache['rootreach_entry']), 'parent retains actual ENTRY')
        need(old_audit['same177_cases_world_state_order_bound'] is True and old_audit['Fresh6_read'] is False,
             'original whole-source byte audit')
        need(e6_result['scientific_completed'] is True and e6_result['finalization_complete'] is True
             and not e6_result['errors'] and not e6_result['denied_events'], 'completed original E6 producer')
        need(e6_result['raw_forward_layout']['record_bytes'] == 400
             and e6_result['raw_forward_layout']['fields']['q'] == [0,6]
             and e6_result['counts']['fixed_nonQ_output_word_comparisons'] == 3618248
             and e6_result['counts']['fixed_nonQ_output_word_mismatches'] == 0,
             'original saved q6 layout and completed same-profile nonQ comparison')
        need(pin(cache['e6_checkpoint']) == {k:e6_result['candidate'][k] for k in ('bytes','sha256')},
             'same whole E6 checkpoint; no model parsing')
        need(restored['status'] == 'ALL_531_REQUIRED_ORIGINALS_BYTE_IDENTICAL'
             and restored['states'] == 76984 and restored['worlds'] == 177,
             'full earlier original-byte restoration')
        restored_forward = {x['ordinal']:x for x in restored['required_files'] if x['kind'] == 'forward50'}
        for law in ('independent','learned'):
            got=tuple((x['ordinal'],x['case_id'],x['state'],x['e6_action'],x['R3_action']) for x in identities[law]['union'])
            need(got == core.TARGETS, 'same complete six union restorations per law')
        need(len(protocol['selected']) == 6, 'fixed six state descriptors')
        binding_completed = True
        store.json('INPUT_BINDING.json', {'key':KEY,'complete_input_pins':protocol['files'],
                   'checkpoint_parsed':False,'value_vectors_or_law_edges_read_for_computation':False})
        file_roles = {x['role']:x for x in protocol['files']}
        for order, (selected, identity) in enumerate(zip(protocol['selected'], core.TARGETS)):
            budget()
            ordinal, case_id, state, old_action, target = identity
            need(tuple(selected['identity']) == identity, 'literal six-row selection and order')
            location = locators[ordinal]
            n = selected['states']
            need(location['ordinal'] == ordinal and location['case_id'] == case_id
                 and location['states'] == n and location['root'] == 0
                 and location['public_id'] == selected['public_id'], 'original case/state identity')
            reach_case = root_result['cases'][ordinal]
            need(reach_case['ordinal'] == ordinal and reach_case['case_id'] == case_id
                 and reach_case['states'] == n, 'actual reachability result uses the same case axis')
            roles = selected['roles']
            expected = {'world':location['world'],
                        'r3_actions':location['policies']['r3']['ACTIONS.u8'],
                        'e6_actions':location['policies']['e6']['ACTIONS.u8'],
                        'forward':restored_forward[ordinal]}
            for kind, item in expected.items():
                need(pin(cache[roles[kind]]) == {k:item[k] for k in ('bytes','sha256')},
                     'selected original whole-file '+kind)
            folder = 'cases/%03d_%s/' % (ordinal, case_id)
            for kind, basename in (('forward','candidate_FORWARD.f64le'), ('e6_actions','candidate_ACTIONS.u8')):
                need(pin(cache[roles[kind]]) == {k:artifacts[folder+basename][k] for k in ('bytes','sha256')},
                     'same-call actual producer '+kind)
            with gzip.GzipFile(fileobj=io.BytesIO(cache[roles['world']]), mode='rb') as stream:
                world_raw = stream.read(16*MIB+1)
                need(len(world_raw) <= 16*MIB and stream.read(1) == b'', 'bounded whole original world JSON')
            counts['world_JSON_decodes'] += 1
            counts['world_JSON_uncompressed_bytes'] += len(world_raw)
            world = json.loads(world_raw, parse_float=str)
            need(world['root'] == 0 and world['public']['id'] == selected['public_id']
                 and len(world['states']) == n and len(world['masks']) == n
                 and 0 <= state < n, 'original world, root and state axis')
            forward = cache[roles['forward']]
            e6_actions, r3_actions = cache[roles['e6_actions']], cache[roles['r3_actions']]
            need(len(forward) == 400*n and len(e6_actions) == n and len(r3_actions) == n,
                 'original 50-word forward and two action axes')
            q6 = forward[400*state:400*state+48]
            raw_pin = store.raw('ROW_%02d_Q6.f64le' % order, q6)
            store.event({'stage':'saved_row_comparison_intent','order':order,'ordinal':ordinal,'state':state})
            row = core.inspect_saved_row(identity, q6, world['masks'][state],
                                         e6_actions[state], r3_actions[state], counts)
            row.update({'q6_output':raw_pin, 'original_forward_offset_bytes':400*state,
                        'original_source_pins':{k:file_roles[v] for k,v in roles.items()},
                        'no_new_forward_or_terminal_evaluation':True})
            row_pin = store.json('ROW_%02d_RESULT.json' % order, row)
            results.append({'identity':list(identity),'row_result':row_pin,
                            'constant_rows_passed':row['constant_rows_passed'],
                            'fixed_terminal_checks':row['fixed_terminal_checks']})
            counts['selected_states_completed'] += 1
            store.event({'stage':'saved_row_comparison_completed','order':order})
        need(counts['selected_states_completed'] == 6 and counts['world_JSON_decodes'] == 6
             and counts['saved_F64_word_reads'] == counts['finite_word_checks'] == 36
             and counts['saved_score_descriptions'] == 36
             and counts['saved_first_legal_calls'] == 6
             and counts['saved_first_legal_comparisons'] <= 30
             and counts['terminal_target_states'] == 2
             and counts['fixed_terminal_target_comparisons'] <= 4
             and counts['continuation_target_states_not_decided_by_this_gate'] == 4,
             'exact six-row and finite comparison budgets')
        budget()
        after = observe()
        need(after['control_bits'] == before['control_bits'], 'unchanged numerical environment controls')
        store.json('RUNTIME_AFTER.json', after)
        need(not denials, 'no runtime audit denial')
        completed = True
    except BaseException as exc:
        errors.append({'stage':'runtime_binding_or_saved_row_comparison',
                       'type':type(exc).__name__,'message':str(exc)[:2000]})
    finally:
        signal.alarm(0)
        try:
            store.event({'stage':'terminal_computation','completed_rows':counts['selected_states_completed'],
                         'comparison_body_completed':completed})
        except BaseException as exc:
            errors.append({'stage':'terminal_event','type':type(exc).__name__,'message':str(exc)[:1000]})
        errors.extend(store.close_all())
    completed = bool(completed and not errors and not denials and not store.poisoned)
    constant_passed = all(x['constant_rows_passed'] for x in results) if completed else None
    index = store.json('OUTPUT_INDEX.json', {'key':KEY,'files':list(store.records.values()),
                       'poisoned':store.poisoned,'self_and_RESULT_and_ENTRY_excluded':True}, terminal=True)
    result = {'schema':'six-fixed-terminal-gate-result-v1','key':KEY,
              'scientific_completed':completed,'binding_completed':binding_completed,
              'constant_gate_passed':constant_passed,
              'status':('FIXED_TERMINAL_NECESSARY_CONDITIONS_PASS' if constant_passed else
                        'FIXED_TERMINAL_NECESSARY_CONDITIONS_FAIL') if completed else 'FAILED_OR_PARTIAL',
              'errors':errors,'denied_events':denials,'output_poisoned':store.poisoned,
              'counts':counts,'floating_environment_metadata_calls':fenv_calls,
              'rows':results,'output_index':index,
              'new_forward_DP_Actor_native_solver_training_candidates':0,
              'new_H_dot_exp_sigmoid_RN_or_value_Fraction_operations':0,
              'all_46686_original_predicates_reexecuted':False,
              'Fresh6_read':False,'automatic_retry':False,
              'interpretation':'A failed fixed-terminal inequality excludes the prescribed six-action Q-only target with these fixed terminal scores. A pass is necessary only and does not prove any Q147 feasible point, actual full Actor, fixed-root value gain, or global NDU admission.',
              'worker_cpu_ns_before_final_JSON':time.process_time_ns()-start_cpu,
              'worker_process_cpu_total_ns_before_final_JSON':time.process_time_ns(),
              'worker_wall_ns_before_final_JSON':time.monotonic_ns()-start_wall}
    result_pin = store.json('RESULT.json', result, terminal=True)
    exit_code = 0 if completed else 2
    store.json('ENTRY_RESULT.json', {'schema':'six-fixed-terminal-worker-entry-result-v1','key':KEY,
               'scientific_completed':completed,'entry_exit_code':exit_code,'errors':errors,
               'runtime_denials':denials,'is_independent_watchdog':False,'result':result_pin,
               'final_success_requires_parent_wait4_full_output_and_archive_checks':True}, terminal=True)
    print(json.dumps({'key':KEY,'scientific_completed':completed,'constant_gate_passed':constant_passed,
                      'result':result_pin},sort_keys=True),flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
