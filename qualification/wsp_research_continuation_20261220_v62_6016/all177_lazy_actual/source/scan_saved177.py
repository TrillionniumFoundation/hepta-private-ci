"""One bounded source-bound all177 lazy scan; no Actor, policy DP or fitting."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

KEY = 'wsp601614-all177-two-law-lazy-envelope-20261221-v1'
MIB = 1048576

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def module(name, raw, origin):
    need(name not in sys.modules, 'fresh pinned source module')
    value = types.ModuleType(name)
    value.__file__, value.__package__ = origin, ''
    sys.modules[name] = value
    exec(compile(raw, origin, 'exec', dont_inherit=True), value.__dict__)
    return value

def failure(exc, stage):
    frames, tb = [], exc.__traceback__
    while tb is not None and len(frames) < 24:
        frames.append({'file': tb.tb_frame.f_code.co_filename, 'line': tb.tb_lineno,
                       'function': tb.tb_frame.f_code.co_name})
        tb = tb.tb_next
    return {'stage': stage, 'type': type(exc).__name__, 'message': str(exc)[:2000], 'frames': frames}

def interrupted(signum, frame):
    raise TimeoutError('fixed worker resource signal ' + str(signum))

def main():
    need(len(sys.argv) == 4, 'protocol path/SHA and scientific output')
    start_cpu, start_wall = time.process_time_ns(), time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MIB, MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, interrupted)
    signal.signal(signal.SIGXCPU, interrupted)
    signal.alarm(40)
    protocol_path = Path(sys.argv[1])
    raw = protocol_path.read_bytes()
    need(len(raw) <= MIB and pin(raw)['sha256'] == sys.argv[2], 'whole frozen protocol')
    p = json.loads(raw)
    need(p['schema'] == 'all177-ungrouped-lazy-protocol-v1' and p['key'] == KEY,
         'unique new all177 objective')
    need(p['limits'] == {'saved_value_fraction_parses': 307936,
        'saved_value_delta_subtractions': 153968, 'state_plan_rows_completed': 76984,
        'numeric_gamma_rows': 1772, 'selected_edge_items': 113408,
        'normalized_fraction_bits': 32768}, 'literal arithmetic limits')
    out = Path(sys.argv[3])
    need(str(out) == p['scientific_output'] and out.is_absolute() and out.resolve() == out
         and out.is_dir() and not list(out.iterdir()), 'exact new empty scientific directory')
    need(os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         'literal one-core low-priority process')
    def budget():
        need(time.process_time_ns() - start_cpu <= 28000000000
             and time.monotonic_ns() - start_wall <= 40000000000, 'cooperative scan budget')
    need(set(p['sources']) == {'runtime', 'binder', 'core', 'pages'}, 'four fixed helper roles')
    ri = p['sources']['runtime']
    rb = Path(ri['path']).read_bytes()
    need(pin(rb) == {k: ri[k] for k in ('bytes', 'sha256')}, 'bootstrap runtime source pin')
    runtime = module('lazy177_runtime', rb, ri['path'])
    observe, fenv_counts = runtime.environment(p['runtime'])
    before_fenv = observe()
    modules = {}
    for name in ('binder', 'core', 'pages'):
        item = p['sources'][name]
        modules[name] = module('lazy177_' + name, runtime.read_bound(item), item['path'])
    core, binder, pages_module = (modules[k] for k in ('core', 'binder', 'pages'))
    all_items = [p['worker'], *p['sources'].values(), *p['provenance'].values(), *p['data_files']]
    allowed = {item['path'] for item in all_items + p['runtime']['images']}
    allowed.add(str(protocol_path))
    denials = runtime.install_audit(allowed, out, {x['path'] for x in p['sources'].values()})
    store = pages_module.Store(out)
    account = core.Accounting(p['limits'], budget)
    errors, cases, current = [], [], {'stage': 'source_and_producer_binding'}
    body_finished, ending_pins, after_fenv = False, False, None
    def read_task(item):
        data = runtime.read_bound(item)
        account.hit('task_whole_file_read_calls')
        account.hit('task_whole_file_read_bytes', len(data))
        return data
    try:
        read_task(p['worker'])
        for item in p['sources'].values():
            read_task(item)
        store.json('STARTED.json', {'key': KEY, 'protocol_sha256': sys.argv[2],
            'stage': 'before world/values decoding and new Gamma',
            'source_loader_whole_reads': 4, 'runtime_image_reads': len(p['runtime']['images']),
            'new_Actor_calls': 0, 'new_DP_passes': 0, 'new_Gamma_rows': 0})
        store.json('RUNTIME_BEFORE.json', {'python_version': list(sys.version_info[:3]),
            'python_executable': sys.executable, 'fenv': before_fenv,
            'cpu_limit': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'AS_limit': list(resource.getrlimit(resource.RLIMIT_AS)),
            'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0)})
        body, cached, binding = binder.bind(p, read_task)
        store.json('INPUT_BINDING.json', binding)
        budget()
        for ordinal, item in enumerate(body):
            case, selected = item['case'], item['selected']
            current = {'ordinal': ordinal, 'case_id': case['case_id'], 'stage': 'original_JSON_decode'}
            store.event({'kind': 'WORLD_BEGIN', 'ordinal': ordinal, 'case_id': case['case_id']})
            world, decoded_bytes = binder.compressed_json(cached[selected['world']['recovered_path']], 16 * MIB)
            account.hit('world_JSON_decodes')
            account.hit('world_JSON_uncompressed_bytes', decoded_bytes)
            value_objects = {'r3': {}, 'e6': {}}
            for role in ('r3', 'e6'):
                for law in core.LAWS:
                    desc = selected[role + '/' + law + '_VALUES.json.gz']
                    obj, decoded_bytes = binder.compressed_json(cached[desc['recovered_path']], 16 * MIB)
                    value_objects[role][law] = obj
                    account.hit('saved_value_JSON_decodes')
                    account.hit('saved_value_JSON_uncompressed_bytes', decoded_bytes)
            a0 = cached[selected['r3/ACTIONS.u8']['recovered_path']]
            a1 = cached[selected['e6/ACTIONS.u8']['recovered_path']]
            page = pages_module.Pages(store, ordinal, case['states'])
            root_record = []
            current['stage'] = 'lazy_exact_scan'
            gamma_before = account.counts.get('numeric_gamma_rows', 0)
            def emit(row):
                page.append(row)
                current['last_complete_state'] = row[0]
                if row[0] == 0:
                    root_record.append(row)
            actions, local = core.plan_world(world, case, a0, a1, value_objects, account, emit)
            local['numeric_gamma_rows'] = account.counts.get('numeric_gamma_rows', 0) - gamma_before
            need(local['numeric_gamma_rows'] <= 2 * local['changed_action_negative_union'],
                 'ungrouped conditional two-Gamma bound')
            page_index = page.finish()
            action_pin = store.raw('WORLD_%03d_ABSTRACT_PLAN.u8' % ordinal, actions)
            local.update(ordinal=ordinal, case_id=case['case_id'], source_group=case['source_group'],
                         stratum=case['stratum'], root_record=root_record[0],
                         plan_is_neural_candidate=False, unresolved_action_sentinel=255)
            summary_pin = store.json('WORLD_%03d_SUMMARY.json' % ordinal,
                                     {'summary': local, 'pages': page_index, 'abstract_plan': action_pin})
            compact = {k: local[k] for k in ('ordinal', 'case_id', 'source_group', 'stratum',
                'states', 'same_action', 'different_action', 'kept_e6', 'restored_R3',
                'two_parent_sufficient_conflicts', 'negative_delta_states', 'negative_delta_union',
                'changed_action_negative_union', 'proof_records', 'numeric_gamma_records',
                'unrequested_records', 'numeric_gamma_rows', 'complete_two_parent_sufficient_plan',
                'root_selected_action_or_255')}
            compact.update(root_delta_signs=root_record[0][3:5], summary_file=summary_pin)
            cases.append(compact)
            account.hit('worlds_completed')
            store.event({'kind': 'WORLD_COMPLETE', 'ordinal': ordinal,
                         'Gamma_rows': local['numeric_gamma_rows'],
                         'restricted_conflicts': local['two_parent_sufficient_conflicts']})
            budget()
        for name, expected in (('worlds_completed', 177), ('world_JSON_decodes', 177),
                ('saved_value_JSON_decodes', 708), ('saved_value_fraction_parses', 307936),
                ('saved_value_delta_subtractions', 153968), ('delta_sign_classifications', 153968),
                ('state_mask_and_action_bindings', 76984), ('state_plan_rows_completed', 76984)):
            need(account.counts.get(name) == expected, 'complete fixed count: ' + name)
        need(sum(c['proof_records'] + c['numeric_gamma_records'] + c['unrequested_records']
                 for c in cases) == 4 * 76984, 'all four Gamma decisions per state recorded')
        need(sum(c['numeric_gamma_records'] for c in cases) == account.counts.get('numeric_gamma_rows', 0),
             'numeric records equal admitted Gamma calls')
        body_finished = True
    except BaseException as exc:
        errors.append(failure(exc, current.copy()))
    try:
        for item in all_items:
            read_task(item)
        need(protocol_path.read_bytes() == raw, 'unchanged full protocol')
        for item in p['runtime']['images']:
            runtime.read_bound(item, image=True)
        ending_pins = True
        after_fenv = observe()
        need(after_fenv['control_bits'] == before_fenv['control_bits'], 'same floating-point control bits')
        store.json('RUNTIME_AFTER.json', {'fenv': after_fenv, 'metadata_calls': fenv_counts,
                                        'all_original_input_and_source_bytes_unchanged': True})
    except BaseException as exc:
        errors.append(failure(exc, 'ending_source_and_profile'))
    try:
        store.event({'kind': 'TERMINAL', 'body_finished': body_finished,
                     'worlds_completed': len(cases), 'errors': len(errors), 'denied': len(denials)})
    except BaseException as exc:
        errors.append(failure(exc, 'terminal_event'))
    errors.extend(store.close_all())
    complete = body_finished and ending_pins and after_fenv is not None and not errors and not denials \
               and not store.poisoned and all(x['complete'] for x in store.records.values())
    index_pin = None
    try:
        index_pin = store.json('OUTPUT_INDEX.json', {'files': list(store.records.values()),
            'self_and_RESULT_and_ENTRY_excluded': True, 'physical_prefix_bytes': store.total,
            'poisoned': store.poisoned}, terminal=True)
    except BaseException as exc:
        complete = False
        errors.append(failure(exc, 'output_index'))
    result = {'schema': 'all177-ungrouped-lazy-result-v1', 'key': KEY,
        'scientific_completed': complete,
        'status': 'COMPLETE_LAZY_SUFFICIENT_ACTION_SCAN' if complete else 'FAILED_WITH_PREFIX',
        'errors': errors, 'denied_events': denials, 'current': current,
        'all_worlds_have_complete_two_parent_sufficient_plan':
            complete and all(c['complete_two_parent_sufficient_plan'] for c in cases),
        'cases': cases, 'counts': account.counts, 'normalized_fraction_max_bits': account.maxbits,
        'normalized_bits_do_not_bound_unreduced_internal_integers': True,
        'floating_environment_metadata_calls': fenv_counts,
        'new_Actor_calls': 0, 'new_parent_or_selected_policy_DP_passes': 0,
        'new_HIA_calls': 0, 'new_solver_training_or_parameter_candidates': 0,
        'grouped_alias_constraints_evaluated': False, 'selected_root_replaced': False,
        'Fresh6_read': False,
        'probability_semantics': 'JSON to F64 to exact Fraction, exact row normalization',
        'same_action_proof_uses_bound_original_exact_Bellman_producers': True,
        'new_full_Bellman_residual_check': False,
        'abstract_plan_is_not_a_shared_weight_realization_or_deployment': True,
        'two_parent_sufficient_conflict_is_not_general_value_infeasibility': True,
        'all_state_value_floor_theorem_is_conditional_on_complete_plan_and_original_common_laws': True,
        'no_new_selected_policy_value_or_global_NDU_reported': True,
        'output_index': index_pin, 'output_poisoned': store.poisoned,
        'worker_cpu_ns_before_final_JSON': time.process_time_ns() - start_cpu,
        'worker_wall_ns_before_final_JSON': time.monotonic_ns() - start_wall,
        'worker_process_cpu_total_ns_before_final_JSON': time.process_time_ns(),
        'cost_scope': 'whole process independently measured by parent wait4; named counts are not machine instructions'}
    result_pin = store.json('RESULT.json', result, terminal=True)
    entry = {'schema': 'all177-worker-entry-result-v1', 'key': KEY,
             'scientific_completed': complete, 'entry_exit_code': 0 if complete else 2,
             'result': result_pin, 'errors': errors, 'runtime_denials': denials,
             'is_independent_watchdog': False,
             'final_success_requires_parent_wait4_full_output_and_archive_checks': True}
    store.json('ENTRY_RESULT.json', entry, terminal=True)
    signal.alarm(0)
    print(json.dumps({'key': KEY, 'scientific_completed': complete, 'RESULT': result_pin,
                      'worlds_completed': len(cases), 'numeric_Gamma': account.counts.get('numeric_gamma_rows', 0)}))
    return 0 if complete else 2

if __name__ == '__main__':
    raise SystemExit(main())
