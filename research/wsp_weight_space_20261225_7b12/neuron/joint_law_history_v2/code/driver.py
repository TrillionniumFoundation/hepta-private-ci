"""One frozen finite experiment; complete source, counts and partial evidence."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import codec
import data
from durable import Evidence, atomic, json_bytes, pin
from hull_core import Compiler, action_at, partition
from pmf import Replay, mix, metrics
import qualification
from reference import Reference


def digest(path):
    raw = path.read_bytes()
    return pin(raw)


def main(folder):
    assert __debug__ and sys.version_info >= (3, 11)
    sys.set_int_max_str_digits(30000)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 190))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    def deadline(signum, frame):
        raise TimeoutError('FROZEN_SCIENCE_DEADLINE')
    signal.signal(signal.SIGXCPU, deadline)
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(225)
    begin_cpu, begin_wall = time.process_time(), time.perf_counter()
    root = Path(folder)
    state = {'schema': 'joint-law-history-study-v1', 'completed': False,
        'phase': 'INITIALIZING_EVIDENCE', 'active_operation': None, 'input_counts': {},
        'profiles': [], 'profile_counts': {}, 'costs': [], 'new_worlds': 0,
        'original_Actor_forwards': 0, 'weight_updates': 0, 'gradient_updates': 0,
        'new_kernel_construction': 0, 'fresh_entropy_draws': 0,
        'secondary_law_is_exposed_planning_input': True,
        'global_NDU_quality_or_population_claim': False}
    writer = None
    serial = 0
    current_phase = None
    current_start = None
    def flush():
        state['CPU_seconds_so_far'] = time.process_time() - begin_cpu
        state['wall_seconds_so_far'] = time.perf_counter() - begin_wall
        state['maximum_RSS_bytes_so_far'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        if writer is not None:
            state['evidence'] = writer.inventory()
        encoded = json_bytes(state)
        assert len(encoded) <= 512 * 1024
        atomic(Path('SUMMARY.json'), encoded)
    def phase(name, bound):
        nonlocal serial, current_phase, current_start
        if current_phase is not None:
            state['costs'].append({'phase': current_phase,
                'CPU_seconds': time.process_time() - current_start[0],
                'wall_seconds': time.perf_counter() - current_start[1],
                'completed': True})
        serial += 1
        state['phase'] = name
        state['active_operation'] = bound
        writer.add('PHASE_' + str(serial).zfill(3) + '_INTENT.json', json_bytes({
            'phase': name, 'bounds_for_unfinished_operation': bound,
            'known_counts_before': {'inputs': state['input_counts'], 'profiles': state['profile_counts']}}))
        flush()
        current_phase = name
        current_start = (time.process_time(), time.perf_counter())
    try:
        writer = Evidence(Path('.'))
        flush()
        bindings = json.loads((root / 'SOURCE_BINDINGS.json').read_bytes())
        for name, expected in bindings['files'].items():
            assert digest(root / name) == expected
        protocol = json.loads((root / 'PROTOCOL.json').read_bytes())
        assert protocol['request_id'] == 'wsp25-7b12-joint-law-history-v2'
        state['source_bindings'] = digest(root / 'SOURCE_BINDINGS.json')
        state['protocol'] = digest(root / 'PROTOCOL.json')
        state['environment'] = {'Python': sys.version, 'byteorder': sys.byteorder,
            'affinity': sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None}
        writer.add('SOURCE_BINDINGS.json', (root / 'SOURCE_BINDINGS.json').read_bytes())
        writer.add('PROTOCOL.json', (root / 'PROTOCOL.json').read_bytes())
        phase('SYNTHETIC_QUALIFICATION', {'actual_graph_DPs': [0, 0],
            'synthetic_fixtures_started': [0, 4], 'unreturned_synthetic_counts': 'UNKNOWN'})
        synthetic = qualification.run()
        assert synthetic['passed'] is True and len(synthetic['fixtures']) == 4
        state['qualification_artifact'] = codec.store_document(writer, 'SYNTHETIC_QUALIFICATION', synthetic)
        state['synthetic_qualification_completed'] = True
        phase('ORIGINAL_INPUT_VALIDATION', {'paired_nodes_validated': [0, 396],
            'new_graph_builds': [0, 0], 'new_value_DPs': [0, 0]})
        input_counts = defaultdict(int)
        state['input_counts'] = input_counts
        inputs = json.loads((root / 'INPUT_PINS.json').read_bytes())
        old_protocol = json.loads((root / 'OLD_INPUT_PROTOCOL.json').read_bytes())
        laws, correction = data.load(root / 'inputs', inputs['files'], old_protocol, input_counts)
        state['input_validation_artifact'] = codec.store_document(writer, 'INPUT_VALIDATION', {
            'pins': inputs, 'counts': dict(input_counts),
            'secondary_max_raw_probability_row_sum_correction': correction,
            'normalization_is_declared_reference_semantics': True,
            'deterministic_WAIT_prefix': [0, 2, 9, 23, 66],
            'terminal_physical_fee_not_subtracted_per_step': True})
        eta = F(84307385024375687, 72057594037927936)
        cost = F(1, 100)
        for ordinal, (node, depth, prior_calls) in enumerate(((0, 2, 0), (66, 2, 4))):
            name = 'ROOT_' + str(node).zfill(3)
            counts = defaultdict(int)
            state['profile_counts'][name] = counts
            phase(name + '_ENVELOPE', {'compiler_complete_nodes': [0, 64],
                'explicit_checked_Fraction_results': [0, 2000000],
                'new_Actor_forwards': [0, 0], 'unknown_work_after_last_checkpoint': True})
            compiler = Compiler(laws, eta, cost, counts, completed_node=lambda key, value: flush())
            heads = compiler.compile(node, depth)
            phase(name + '_CARTESIAN_REFERENCE', {'reference_nodes_completed': [0, 64],
                'cartesian_policy_vectors': [0, 20000], 'unreturned_work_is_not_zero': True})
            reference = Reference(laws, eta, cost, counts)
            trees = reference.trees(node, depth)
            assert set(trees) == set(heads['actions'])
            certificates = {action: compiler.algebra.certificate(heads['actions'][action], trees[action])
                            for action in sorted(trees)}
            all_trees = tuple(vector for action in sorted(trees) for vector in trees[action])
            global_certificate = compiler.algebra.certificate(heads['value'], all_trees)
            pieces = partition(compiler.algebra, heads)
            phase(name + '_NORMALIZED_BAYES', {'root_queries': [0, 515],
                'reference_node_cache_entries': [0, 8192], 'unreturned_work_is_not_zero': True})
            query_points = {F(0), F(1, 2), F(1)}
            query_points.update(point['theta'] for point in pieces['points'])
            query_points.update((piece['low'] + piece['high']) / 2 for piece in pieces['open_intervals'])
            assert len(query_points) <= 515
            queries = []
            for index, theta in enumerate(sorted(query_points)):
                best, scores = action_at(compiler.algebra, heads, theta)
                normalized = reference.bayes(node, depth, theta)
                assert scores == normalized
                independent_action = min(normalized)
                for action in sorted(normalized):
                    if normalized[action] > normalized[independent_action]:
                        independent_action = action
                assert independent_action == best
                counts['root_normalized_Bayes_action_queries_matched'] += len(scores)
                counts['root_normalized_Bayes_queries_completed'] += 1
                queries.append({'theta': theta, 'scores': scores, 'action': best})
                if (index + 1) % 16 == 0:
                    flush()
            phase(name + '_FIXED_THREE_PRIOR_PMFS', {'component_PMFS': [0, 6],
                'component_PMF_mixtures': [0, 3], 'PMF_cache_nodes': [0, 4096],
                'unreturned_work_is_not_zero': True})
            replay = Replay(compiler, counts)
            pmfs = []
            pmf_aggregate = []
            for theta in (F(0), F(1, 2), F(1)):
                component = []
                for law in (0, 1):
                    distribution = replay.replay(node, depth, theta, law)
                    component.append(distribution)
                    counts['component_root_PMFS_completed'] += 1
                    flush()
                combined = mix(component[0], component[1], theta, counts)
                summaries = [metrics(values, eta, prior_calls, counts) for values in component]
                combined_summary = metrics(combined, eta, prior_calls, counts)
                action, scores = action_at(compiler.algebra, heads, theta)
                assert combined_summary['fixed_eta_lower_bound'] + eta / 4 + cost * prior_calls == max(scores.values())
                perfect_law_information = theta * compiler.algebra.value(heads['value'], F(1))
                perfect_law_information += (1 - theta) * compiler.algebra.value(heads['value'], F(0))
                information_gap = perfect_law_information - max(scores.values())
                assert information_gap >= 0
                pmfs.append({'theta': theta, 'action': action,
                    'components': [[{'reward': reward, 'suffix_calls': calls, 'probability': p}
                                    for (reward, calls), p in sorted(values.items())] for values in component],
                    'mixture': [{'reward': reward, 'suffix_calls': calls, 'probability': p}
                                for (reward, calls), p in sorted(combined.items())],
                    'component_metrics': summaries, 'mixture_metrics': combined_summary,
                    'perfect_law_information_upper_gap': information_gap,
                    'PMF_fixed_eta_value_equals_compiled': True})
                pmf_aggregate.append({'theta': str(theta), 'action': action,
                    'mixture_metrics_display': {key: float(value) for key, value in combined_summary.items()},
                    'component_metrics_display': [{key: float(value) for key, value in values.items()} for values in summaries],
                    'perfect_law_information_upper_gap_display': float(information_gap)})
                flush()
            assert counts['component_root_PMFS_completed'] == 6
            assert counts['component_PMF_mixtures_completed'] == 3
            phase(name + '_COMPLETE_EXACT_EVIDENCE', {'complete_document_saves': [0, 1],
                'unreturned_fraction_and_IO_work_is_not_zero': True})
            document = {'node': node, 'original_state': laws[0][node]['state'], 'tick': laws[0][node]['tick'],
                'depth': depth, 'prior_calls': prior_calls, 'eta': eta, 'call_cost': cost,
                'learned_secondary_conditional_order': True, 'heads': heads,
                'independent_Cartesian_policy_vectors': trees, 'certificates': certificates,
                'global_certificate': global_certificate, 'all_theta_partition': pieces,
                'normalized_Bayes_queries': queries, 'fixed_prior_PMFS': pmfs,
                'controller_decisions': [{'node': key[0], 'depth': key[1], 'theta': key[2], 'action': action}
                    for key, action in sorted(replay.decisions.items())], 'counts': dict(counts)}
            artifact = codec.store_document(writer, name, document)
            aggregate = {'node': node, 'depth': depth, 'prior_calls': prior_calls,
                'all_theta_exact_value_certificate': True,
                'root_action_hull_vector_counts': {str(a): len(hull['vectors']) for a, hull in heads['actions'].items()},
                'global_value_hull_vectors': len(heads['value']['vectors']),
                'partition_points': len(pieces['points']), 'open_intervals': len(pieces['open_intervals']),
                'root_normalized_Bayes_queries': len(queries), 'component_root_PMFS': 6,
                'mixture_PMFS': 3, 'fixed_priors': pmf_aggregate, 'artifact': artifact}
            state['profiles'].append(aggregate)
            flush()
        assert len(state['profiles']) == 2
        assert sum(x['component_root_PMFS'] for x in state['profiles']) == 12
        phase('COMPLETE', {'scientific_operations_remaining': [0, 0]})
        state['active_operation'] = None
        state['completed'] = True
    except BaseException as exc:
        state['completed'] = False
        state['failure'] = {'type': type(exc).__name__, 'message': str(exc)[:256]}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        if current_phase is not None:
            state['costs'].append({'phase': current_phase,
                'CPU_seconds': time.process_time() - current_start[0],
                'wall_seconds': time.perf_counter() - current_start[1],
                'completed': bool(state['completed'])})
        state['CPU_seconds_before_final_evidence'] = time.process_time() - begin_cpu
        state['wall_seconds_before_final_evidence'] = time.perf_counter() - begin_wall
        state['final_IO_time_is_in_outer_child_receipt'] = True
        try:
            if writer is not None:
                result = {key: value for key, value in state.items() if key != 'evidence'}
                result_raw = json_bytes(result)
                assert len(result_raw) <= 512 * 1024
                state['result_record'] = writer.add('RESULT.json', result_raw, reserved=True)
            else:
                state['completed'] = False
                state['result_record'] = None
        except BaseException as exc:
            state['completed'] = False
            state['result_persistence_failure'] = type(exc).__name__
        finally:
            flush()
    return state['completed']


if __name__ == '__main__':
    complete = main(sys.argv[1])
    print(json.dumps({'scientific_completed': complete, 'original_Actor_forwards': 0}), flush=True)
    raise SystemExit(0 if complete else 1)
