"""One bounded original-root boolean traversal; no values, Gamma, Actor or fitting."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

KEY = 'wsp601614-all177-original-root-reachability-20261221-v1'
MIB = 1048576
LIMITS = {'worlds': 177, 'states': 76984, 'graph_calls': 177,
          'law_state_visits': 153968, 'selected_parent_rows': 307936,
          'raw_edge_checks': 19707904, 'mass_F64_conversions': 19707904,
          'mode_edge_relaxations': 59123712, 'saved_label_rows': 76984,
          'reachability_body_bytes': 2771424}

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
    protocol_path = Path(sys.argv[1]);raw = protocol_path.read_bytes()
    need(len(raw) <= MIB and pin(raw)['sha256'] == sys.argv[2], 'whole frozen protocol')
    p = json.loads(raw)
    need(p['schema'] == 'all177-original-root-reachability-protocol-v1' and p['key'] == KEY,
         'independent fixed graph-only request')
    need(p['limits'] == LIMITS, 'literal traversal and output limits')
    out = Path(sys.argv[3])
    need(str(out) == p['scientific_output'] and out.is_absolute() and out.resolve() == out
         and out.is_dir() and not list(out.iterdir()), 'exact new empty scientific directory')
    need(os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         'literal one-core low-priority process')
    def budget():
        need(time.process_time_ns() - start_cpu <= 28000000000
             and time.monotonic_ns() - start_wall <= 40000000000, 'cooperative graph budget')
    need(set(p['sources']) == {'runtime', 'binder', 'core', 'pages', 'labels'}, 'five fixed helper roles')
    ri = p['sources']['runtime'];rb = Path(ri['path']).read_bytes()
    need(pin(rb) == {k: ri[k] for k in ('bytes', 'sha256')}, 'bootstrap runtime source pin')
    runtime = module('reach177_runtime', rb, ri['path'])
    observe, fenv_counts = runtime.environment(p['runtime']);before_fenv = observe()
    modules = {}
    for name in ('binder', 'core', 'pages', 'labels'):
        item = p['sources'][name]
        modules[name] = module('reach177_' + name, runtime.read_bound(item), item['path'])
    core, binder, pages_module, labels = (modules[k] for k in ('core', 'binder', 'pages', 'labels'))
    all_items = [p['worker'], *p['sources'].values(), *p['provenance'].values(),
                 *p['data_files'], *p['lazy_producer'].values(), *p['lazy_files']]
    allowed = {item['path'] for item in all_items + p['runtime']['images']}
    allowed.add(str(protocol_path))
    denials = runtime.install_audit(allowed, out, {x['path'] for x in p['sources'].values()})
    store = pages_module.Store(out)
    counts = {};errors = [];cases = [];current = {'stage': 'source_and_producer_binding'}
    body_finished, ending_pins, after_fenv = False, False, None
    def hit(name, n=1):
        need(type(n) is int and n >= 0, 'nonnegative named counter')
        counts[name] = counts.get(name, 0) + n
        if name in LIMITS:
            need(counts[name] <= LIMITS[name], 'frozen counter limit: ' + name)
    def read_task(item):
        b = runtime.read_bound(item)
        hit('task_whole_file_read_calls');hit('task_whole_file_read_bytes', len(b))
        return b
    try:
        read_task(p['worker'])
        for item in p['sources'].values():
            read_task(item)
        store.json('STARTED.json', {'key': KEY, 'protocol_sha256': sys.argv[2],
            'stage': 'before world/label decode and new boolean traversal',
            'graph_call_intents': 0, 'new_Actor_calls': 0, 'new_DP_passes': 0,
            'new_Gamma_rows': 0, 'saved_value_Fraction_parses': 0})
        store.json('RUNTIME_BEFORE.json', {'python_version': list(sys.version_info[:3]),
            'python_executable': sys.executable, 'fenv': before_fenv,
            'cpu_limit': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'AS_limit': list(resource.getrlimit(resource.RLIMIT_AS)),
            'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0)})
        body, cached, binding = binder.bind(p, read_task)
        summaries, lazy_cache, lazy_binding = labels.bind(p, read_task, body)
        store.json('INPUT_BINDING.json', {'original': binding, 'saved_lazy_labels': lazy_binding,
            'saved_compressed_values_read_for_hash_only': True,
            'saved_values_decompressed_or_numerically_parsed': False})
        budget()
        for ordinal, item in enumerate(body):
            case, selected = item['case'], item['selected']
            current = {'ordinal': ordinal, 'case_id': case['case_id'], 'stage': 'world_and_label_decode',
                       'graph_intent_recorded': False, 'graph_returned': False}
            world, size = binder.compressed_json(cached[selected['world']['recovered_path']], 16 * MIB)
            hit('world_JSON_decodes');hit('world_JSON_uncompressed_bytes', size)
            rows = labels.rows_for_world(summaries[ordinal], lazy_cache, case['states'])
            hit('saved_label_rows', len(rows))
            a0 = cached[selected['r3/ACTIONS.u8']['recovered_path']]
            a1 = cached[selected['e6/ACTIONS.u8']['recovered_path']]
            current['stage'] = 'boolean_original_root_traversal'
            hit('graph_call_intents')
            need(counts['graph_call_intents'] <= LIMITS['graph_calls'], 'one whole-world call maximum')
            store.event({'kind': 'GRAPH_INTENT', 'ordinal': ordinal, 'case_id': case['case_id'],
                         'whole_world_edge_cap': 4 * case['states'] * 64})
            current['graph_intent_recorded'] = True
            located = core.locate_world(world, case, a0, a1, rows, budget)
            current['graph_returned'] = True;hit('graph_calls')
            for name, number in located['counts'].items():
                hit(name, number)
            need(located['new_Fraction_parses'] == located['new_probability_normalizations']
                 == located['new_policy_value_DP'] == located['new_Actor_calls']
                 == located['new_training'] == 0, 'graph-only core scope')
            blob = bytearray();layout = [];stats = {};extras = {}
            for law in core.LAWS:
                entry = located['laws'][law];stats[law] = entry['statistics']
                extras[law] = entry['joint_closure_extra_states']
                for mode in core.MODES:
                    stream = entry['streams'][mode]
                    for field, width, dtype in [('reachable_u8', 1, 'u8'),
                            ('discovery_parent_i32le', 4, '<i4'), ('discovery_action_u8', 1, 'u8')]:
                        b = stream[field]
                        need(type(b) is bytes and len(b) == width * case['states'],
                             'whole every-state reachability and discovery witnesses')
                        layout.append({'law': law, 'mode': mode, 'field': field, 'dtype': dtype,
                                       'offset': len(blob), 'bytes': len(b), 'count': case['states']})
                        blob.extend(b)
            need(len(blob) == 36 * case['states'] <= 900000, 'fixed36 bytes per state, no truncation')
            binary_pin = store.raw('WORLD_%03d_REACHABILITY.bin' % ordinal, bytes(blob))
            hit('reachability_body_bytes', len(blob))
            summary = {'ordinal': ordinal, 'case_id': case['case_id'], 'root': 0,
                'states': case['states'], 'source_group': case['source_group'], 'stratum': case['stratum'],
                'streams': binary_pin, 'layout': layout, 'statistics': stats,
                'joint_closure_extra_states': extras, 'counts': located['counts'],
                'saved_root_delta_signs': rows[0][3:5],
                'lazy_complete_two_parent_sufficient_plan':
                    summaries[ordinal]['summary']['complete_two_parent_sufficient_plan'],
                'not_a_policy_or_value_evaluation': True,
                'witness_sentinels': {'root_parent': -1, 'unreached_parent': -2,
                                      'root_or_unreached_action': 255}}
            need(len(pages_module.encoded(summary)) <= 16384, 'bounded complete world summary')
            summary_pin = store.json('WORLD_%03d_SUMMARY.json' % ordinal, summary)
            cases.append({k: summary[k] for k in ('ordinal', 'case_id', 'states', 'source_group',
                'stratum', 'statistics', 'joint_closure_extra_states', 'saved_root_delta_signs',
                'lazy_complete_two_parent_sufficient_plan')})
            cases[-1]['summary_file'] = summary_pin
            hit('worlds');hit('states', case['states'])
            current['stage'] = 'world_all_streams_saved'
            store.event({'kind': 'WORLD_COMPLETE', 'ordinal': ordinal,
                         'raw_edge_checks': located['counts']['raw_edge_checks']})
            budget()
        for name, expected in [('worlds', 177), ('states', 76984), ('graph_calls', 177),
                ('graph_call_intents', 177), ('world_JSON_decodes', 177),
                ('saved_label_rows', 76984), ('state_axis_bindings', 76984),
                ('law_state_visits', 153968), ('reachability_body_bytes', 2771424)]:
            need(counts.get(name) == expected, 'complete fixed count: ' + name)
        body_finished = True
    except BaseException as exc:
        errors.append(failure(exc, current.copy()))
    try:
        for item in all_items:
            read_task(item)
        need(protocol_path.read_bytes() == raw, 'unchanged full protocol')
        for item in p['runtime']['images']:
            runtime.read_bound(item, image=True)
        ending_pins = True;after_fenv = observe()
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
        complete = False;errors.append(failure(exc, 'output_index'))
    result = {'schema': 'all177-original-root-boolean-reachability-result-v1', 'key': KEY,
        'scientific_completed': complete,
        'status': 'COMPLETE_ORIGINAL_ROOT_BOOLEAN_LOCALIZATION' if complete else 'FAILED_WITH_PREFIX',
        'errors': errors, 'denied_events': denials, 'current': current, 'cases': cases, 'counts': counts,
        'counter_scope': 'graph operation counts cover returned whole-world blocks; a failed in-progress core may have additional unretained operations, bounded by its declared per-world caps; process CPU includes them',
        'floating_environment_metadata_calls': fenv_counts,
        'saved_values_read_for_hash_only': True, 'saved_value_Fraction_parses': 0,
        'new_Gamma_rows': 0, 'new_probability_normalizations': 0,
        'new_Actor_calls': 0, 'new_parent_or_selected_policy_DP_passes': 0,
        'new_solver_training_or_parameter_candidates': 0, 'new_native_head_calls': 0,
        'selected_root_replaced': False, 'Fresh6_read': False,
        'union_graph_is_all_two_parent_action_choices_not_a_single_candidate': True,
        'no_occupancy_probability_or_value_gain_reported': True,
        'output_index': index_pin, 'output_poisoned': store.poisoned,
        'worker_cpu_ns_before_final_JSON': time.process_time_ns() - start_cpu,
        'worker_wall_ns_before_final_JSON': time.monotonic_ns() - start_wall,
        'worker_process_cpu_total_ns_before_final_JSON': time.process_time_ns(),
        'cost_scope': 'parent wait4 independently measures whole process; named counts are not instructions'}
    result_pin = store.json('RESULT.json', result, terminal=True)
    entry = {'schema': 'all177-reachability-worker-entry-result-v1', 'key': KEY,
        'scientific_completed': complete, 'entry_exit_code': 0 if complete else 2,
        'result': result_pin, 'errors': errors, 'runtime_denials': denials,
        'is_independent_watchdog': False,
        'final_success_requires_parent_wait4_full_output_and_archive_checks': True}
    store.json('ENTRY_RESULT.json', entry, terminal=True)
    signal.alarm(0)
    print(json.dumps({'key': KEY, 'scientific_completed': complete, 'RESULT': result_pin,
                      'worlds_completed': len(cases), 'graph_calls': counts.get('graph_calls', 0)}))
    return 0 if complete else 2

if __name__ == '__main__':
    raise SystemExit(main())
