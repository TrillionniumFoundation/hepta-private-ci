"""One bounded replay of stored-law representation and probability producers.

This executes pinned original AST methods and their checked matrix arithmetic.
It does not evaluate neural heads, Bellman values, optimizers or new worlds.
All numeric differences are retained; no tolerance silently grants identity.
"""
import time
ENTRY_WALL = time.monotonic()
import argparse
import ast
from collections import Counter
import copy
import ctypes
from functools import lru_cache
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
from types import SimpleNamespace
import zipfile


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, 'duplicate JSON field')
            out[key] = value
        return out
    def bad(value):
        raise ValueError('nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def read(spec):
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'complete input pin: ' + spec['path'])
    return raw


def save_bytes(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, 'complete saved bytes')
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def save(path, value):
    return save_bytes(path, (canonical(value) + '\n').encode())


def usage():
    value = resource.getrusage(resource.RUSAGE_SELF)
    return {'whole_child_CPU_seconds': value.ru_utime + value.ru_stime,
            'wall_seconds_since_module_entry': time.monotonic() - ENTRY_WALL,
            'maxrss_KiB': value.ru_maxrss}


def guard():
    u = usage()
    need(u['whole_child_CPU_seconds'] < 38 and u['wall_seconds_since_module_entry'] < 57,
         'fixed full probability replay budget')
    need(u['maxrss_KiB'] < 750000, 'bounded probability replay resident memory')


def selected(raw, label, names, constants, namespace, transformer=None):
    """Same AST selection/transform rules as the pinned own_context.selected.

    The source bytes already validated are compiled directly; no unbound reread.
    The original selector identity is retained as provenance, not re-executed.
    """
    body, found, found_constants = [], set(), set()
    for node in ast.parse(raw, filename=label).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names:
            need(not node.decorator_list, 'unexpected selected source decorator')
            body.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) for t in node.targets):
            if any(t.id in constants for t in node.targets):
                body.append(node)
                found_constants.update(t.id for t in node.targets if t.id in constants)
    need(found == set(names) and found_constants == set(constants), 'complete exact selected original definitions')
    module = ast.Module(body=body, type_ignores=[])
    if transformer is not None:
        module = transformer().visit(module)
    exec(compile(ast.fix_missing_locations(module), label, 'exec'), namespace)
    return namespace


def compare(np, actual, expected):
    actual, expected = np.asarray(actual, dtype='<f8'), np.asarray(expected, dtype='<f8')
    need(actual.shape == expected.shape and np.isfinite(actual).all() and np.isfinite(expected).all(),
         'complete finite comparison arrays')
    av, ev = np.ascontiguousarray(actual).view('<u8'), np.ascontiguousarray(expected).view('<u8')
    unequal = av != ev
    sign = np.uint64(1 << 63)
    ao = np.where((av & sign) != 0, ~av, av | sign)
    eo = np.where((ev & sign) != 0, ~ev, ev | sign)
    ulps = np.maximum(ao, eo) - np.minimum(ao, eo)
    locations = np.argwhere(unequal)
    samples = []
    for location in locations[:5]:
        index = tuple(map(int, location))
        samples.append({'index': list(index), 'actual_hex': float(actual[index]).hex(),
                        'stored_hex': float(expected[index]).hex(), 'ULP_word_distance': int(ulps[index])})
    return {'shape': list(actual.shape), 'F64_words': int(actual.size),
            'bitwise_mismatch_words': int(np.count_nonzero(unequal)),
            'max_absolute_difference': float(np.max(np.abs(actual-expected))) if actual.size else 0.,
            'max_ULP_word_distance': int(ulps.max()) if actual.size else 0,
            'actual_sha256': sha(actual.tobytes()), 'stored_sha256': sha(expected.tobytes()),
            'first_five_mismatches': samples}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'frozen protocol identity')
    p = parse(raw)
    need(p['status'] == 'FROZEN_AFTER_STATIC_PEER' and p['budget'] == {'combined_CPU_seconds': 40, 'wall_seconds': 60},
         'fixed source replay scope and budget')
    need(read(p['source']) == Path(__file__).read_bytes(), 'actual replay source identity')
    out = Path(p['output']); out.mkdir(parents=True, exist_ok=False)
    work = Counter(original_worlds=0, states=0, model_representation_calls=0, probability_oracle_constructions=0,
        oracle_uncached_mass_calls=0, oracle_future_mass_calls=0, oracle_posterior_calls=0,
        outcomes_calls=0, outgoing_probability_words=0, semantic_complete_rows=0,
        checked_mm_calls=0, checked_mm_reference_scalar_products=0, checked_mm_matmul_audits=0,
        new_neural_forwards=0, new_hidden_forwards=0, new_RN_neural_replays=0, new_policy_DP=0,
        new_optimal_DP=0, new_worlds=0, optimizer_steps=0, parameter_candidates=0,
        forbidden_neural_or_DP_attempts=0)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('probability replay wall guard')))
    signal.setitimer(signal.ITIMER_REAL, 58)
    resource.setrlimit(resource.RLIMIT_CPU, (39, 40))
    try:
        import numpy as np
        need(sys.version_info[:3] == (3, 12, 16) and sys.flags.optimize == 0 and np.__version__ == '2.3.5' and sys.byteorder == 'little'
             and sys.float_info.mant_dig == 53 and ctypes.CDLL(None).fegetround() == 0, 'declared scalar construction profile')
        scalar = parse(read(p['prior_scalar_result']))
        scalar_cost = parse(read(p['prior_scalar_owner_cost']))
        need(scalar['status'] == 'COMPLETE_ALL_ORIGINAL_DISCRETE_SCALAR_PATHS_MATCH'
             and scalar_cost['status'] == 'COMPLETE_WITHIN_BUDGET' and all(scalar_cost['checks'].values())
             and scalar_cost['result'] == p['prior_scalar_result'], 'already-complete original discrete source closure')
        base_protocol = parse(read(p['original_input_protocol']))
        export = parse(read(base_protocol['export']))
        exported = {entry['member']: entry for entry in export['files']}
        sources = parse(read(p['original_sources'])); root = Path(p['original_sources']['path']).parent
        originals, original_pins = {}, []
        for entry in sources['original_files']:
            spec = {'path': str(root/entry['path']), 'bytes': entry['bytes'], 'sha256': entry['sha256']}
            originals[entry['path']] = read(spec); original_pins.append(spec)
        need(len(originals) == 13, 'same original source closure')
        def source(label):
            return sources['semantic_sources'][label]['path']
        arithmetic = selected(originals[source('checked_replay')], source('checked_replay'),
            {'checked_mm', 'MM'}, {'AUDIT'}, {'np': np, 'ast': ast})
        matrix_dimensions = Counter()
        def checked_mm(a, b):
            aa, bb = np.asarray(a), np.asarray(b)
            need(aa.ndim in (1, 2) and bb.ndim in (1, 2), 'fixed original matrix dimensions')
            count = (aa.shape[-1] if aa.ndim == bb.ndim == 1 else
                     aa.shape[0]*bb.shape[1] if aa.ndim == 1 else
                     aa.shape[0]*aa.shape[1] if bb.ndim == 1 else
                     aa.shape[0]*aa.shape[1]*bb.shape[1])
            work['checked_mm_calls'] += 1
            work['checked_mm_reference_scalar_products'] += int(count)
            matrix_dimensions[str(tuple(aa.shape))+'x'+str(tuple(bb.shape))] += 1
            value = arithmetic['checked_mm'](a, b)
            work['checked_mm_matmul_audits'] += 1
            return value
        common = {'np': np, 'Path': Path, 'copy': copy, 'lru_cache': lru_cache, 'checked_mm': checked_mm}
        transform = arithmetic['MM']
        legacy = selected(originals[source('legacy_task')], source('legacy_task'), {'public_features'}, set(), dict(common), transform)
        task = selected(originals[source('joint_task')], source('joint_task'),
            {'validate_public', 'initial', 'legal', 'due_request', 'successor', 'public_features', 'Oracle'},
            {'SCHEMA', 'ACTIONS'}, dict(common, legacy_public_features=legacy['public_features']), transform)
        deployment = selected(originals[source('joint_deploy')], source('joint_deploy'),
            {'prior_mass', 'NumpyPolicy'}, {'SCHEMA', 'THRESHOLDS'}, dict(common, public_features=task['public_features']), transform)
        plan = selected(originals[source('planning')], source('planning'), {'OwnTableLaw'}, set(), {'np': np})
        outcomes_ns = selected(originals[source('run_head_edit')], source('run_head_edit'), {'outcomes'}, set(),
            dict(common, due_request=task['due_request']), transform)
        graph_path = next(name for name in originals if name.endswith('/vendor/value_graph.py'))
        semantic_work = {'semantic_physical_calls': 0, 'semantic_complete_rows': 0}
        semantic = selected(originals[graph_path], graph_path, {'semantic_inputs'}, set(), {'np': np, 'WORK': semantic_work})
        def forbidden(*unused, **unused_kw):
            work['forbidden_neural_or_DP_attempts'] += 1
            raise RuntimeError('neural/head/Bellman/DP method is excluded from producer probability replay')
        # Keep full original classes, replacing only forbidden unreachable methods.
        # Oracle.__init__ still creates its cache, whose value function is this tripwire.
        task['Oracle'].q = forbidden; task['Oracle']._uncached_value = forbidden
        deployment['NumpyPolicy'].predict = forbidden; deployment['NumpyPolicy'].linear = forbidden
        for method, counter in (('_uncached_mass', 'oracle_uncached_mass_calls'),
                                ('future_mass', 'oracle_future_mass_calls'), ('posterior', 'oracle_posterior_calls')):
            original = getattr(task['Oracle'], method)
            def counted(self, *args, _original=original, _counter=counter, **kw):
                work[_counter] += 1
                return _original(self, *args, **kw)
            setattr(task['Oracle'], method, counted)
        original_represent = deployment['NumpyPolicy'].represent
        def represent(self, *args, **kw):
            work['model_representation_calls'] += 1
            return original_represent(self, *args, **kw)
        deployment['NumpyPolicy'].represent = represent
        ctx = SimpleNamespace(**task, deploy=deployment)
        model_archive_raw = read(base_protocol['model_archive'])
        with zipfile.ZipFile(io.BytesIO(model_archive_raw)) as archive:
            need(len(archive.namelist()) == len(set(archive.namelist())), 'unique model members')
            model_raw = archive.read('ORIGINAL_KEEP.MODEL.json')
        need(sha(model_raw) == p['anchor_sha256'], 'actual original model file anchor')
        model = parse(model_raw)
        need(model['schema'] == 'joint-policy-v1' and model['family'] == 'renewal'
             and model['n_grid'] == 31 and model['public_dimensions'] == 43
             and model['head_dimensions'] == [85, 48, 4], 'fixed actual renewal model architecture')
        model_object = deployment['NumpyPolicy'](model)
        law = plan['OwnTableLaw'](model_object, ctx)
        need(np.asarray(model['coordinates']).shape == (33,) and model_object.confusion.shape == (2, 2)
             and np.isfinite(model_object.confusion).all() and np.all(model_object.confusion >= 0), 'actual finite fitted decoder')
        world_results, artifacts = [], []
        aggregate = Counter(); max_difference = {}; max_ulp = {}
        need(base_protocol['archive_order'] == p['archive_order'] and len(p['archive_order']) == 16, 'same original world sequence')
        for wi, name in enumerate(p['archive_order']):
            guard()
            record = exported['original/'+name]
            archive_spec = {'path': str(Path(base_protocol['original_directory'])/name),
                            'bytes': record['bytes'], 'sha256': record['sha256']}
            need(archive_spec == scalar['worlds'][wi]['archive'], 'prior scalar closure is for these actual bytes')
            with zipfile.ZipFile(io.BytesIO(read(archive_spec))) as archive:
                need(len(archive.namelist()) == len(set(archive.namelist())), 'unique original graph members')
                members = {name: archive.read(name) for name in archive.namelist()}
            index = parse(members['MEMBER_SHA256.json'])
            need(set(members) == set(index) | {'MEMBER_SHA256.json'}, 'complete original graph member seal')
            for key, identity in index.items():
                need({'bytes': len(members[key]), 'sha256': sha(members[key])} == identity, 'bound original member')
            graph, binding = parse(members['GRAPH.json']), parse(members['BINDINGS.json'])
            states, public = graph['states'], graph['public']; count = len(states)
            need(count == scalar['worlds'][wi]['states']
                 and graph['state_order_sha256'] == scalar['worlds'][wi]['state_order_sha256']
                 and sha(canonical(graph['keys']).encode()) == graph['state_order_sha256'], 'bound original ordered states')
            need(binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == p['anchor_sha256'], 'same model across graph/representation')
            xb = binding['arrays']['X.f64le']
            need(xb['dtype'] == '<f8' and xb['shape'] == [count, 85]
                 and xb['sha256'] == sha(members['X.f64le']) and len(members['X.f64le']) == count*85*8, 'complete X85 stored words')
            expected_x = np.frombuffer(members['X.f64le'], dtype='<f8').reshape(count, 85)
            X, cache_meta = semantic['semantic_inputs'](ctx, public, model_object, states, guard)
            need(X.shape == (count, 85) and np.isfinite(X).all(), 'complete finite reproduced X85')
            work['probability_oracle_constructions'] += 1
            oracle = task['Oracle'](public, law, model_object.confusion)
            posterior = np.empty(count, dtype='<f8')
            for si, state in enumerate(states):
                if si % 128 == 0:
                    guard()
                posterior[si] = oracle.posterior(state)
            need(np.all(posterior >= 0) and np.all(posterior <= 1), 'actual bounded supplied-law posterior')
            terminal = np.c_[np.zeros((count, 4)), 1-2*posterior, 2*posterior-1]
            actual_probabilities, stored_probabilities, branch_index = [], [], []
            max_normalization_error, nonunit_rows = 0., 0
            for si, state in enumerate(states):
                if si % 128 == 0:
                    guard()
                for action in (1, 2, 3):
                    if not graph['masks'][si][action]:
                        need(not graph['edges'][si][action-1], 'illegal action edge absence')
                        continue
                    work['outcomes_calls'] += 1
                    results = outcomes_ns['outcomes'](public, state, action, oracle)
                    stored = graph['edges'][si][action-1]
                    need(len(results) == len(stored), 'same original branch extent')
                    total = 0.
                    for bi, ((probability, completion), (expected, target, fee)) in enumerate(zip(results, stored)):
                        need(math.isfinite(probability) and probability >= 0, 'finite original probability result')
                        # Reuse the already-qualified discrete transition to bind order.
                        after = task['successor'](public, state, action, completion)
                        need(canonical(after) == graph['keys'][target], 'probability belongs to the original successor')
                        actual_probabilities.append(float(probability)); stored_probabilities.append(expected)
                        branch_index.append([si, action, bi, target]); total += probability
                    max_normalization_error = max(max_normalization_error, abs(total-1))
                    nonunit_rows += int(total != 1.)
            need(oracle._value.cache_info().currsize == 0 and work['forbidden_neural_or_DP_attempts'] == 0,
                 'no hidden value recursion or head evaluation')
            probabilities = np.asarray(actual_probabilities, dtype='<f8')
            comparisons = {
                'public43': compare(np, X[:, :43], expected_x[:, :43]),
                'mass33': compare(np, X[:, 43:76], expected_x[:, 43:76]),
                'bank9': compare(np, X[:, 76:85], expected_x[:, 76:85]),
                'posterior': compare(np, posterior, graph['posterior']),
                'terminal6': compare(np, terminal, graph['terminal']),
                'edge_probabilities': compare(np, probabilities, stored_probabilities)}
            analytic_bridge = compare(np, X[:, 83], posterior)
            for component, result in comparisons.items():
                aggregate[component+'_F64_words'] += result['F64_words']
                aggregate[component+'_bitwise_mismatch_words'] += result['bitwise_mismatch_words']
                max_difference[component] = max(max_difference.get(component, 0.), result['max_absolute_difference'])
                max_ulp[component] = max(max_ulp.get(component, 0), result['max_ULP_word_distance'])
            stem = f'{wi:02d}'
            for label, values in (('X85', X), ('POSTERIOR', posterior), ('TERMINAL6', terminal), ('EDGE_PROBABILITIES', probabilities)):
                values = np.asarray(values, dtype='<f8')
                pin = save_bytes(out/(stem+'_'+label+'.f64le'), values.tobytes())
                artifacts.append({**pin, 'dtype': '<f8', 'shape': list(values.shape), 'world_index': wi, 'kind': label})
            index_pin = save(out/(stem+'_EDGE_ORDER.json'), branch_index); artifacts.append({**index_pin, 'kind': 'EDGE_ORDER', 'world_index': wi})
            work['original_worlds'] += 1; work['states'] += count
            work['outgoing_probability_words'] += len(probabilities)
            world_results.append({'archive': archive_spec, 'states': count, 'state_order_sha256': graph['state_order_sha256'],
                'cache': cache_meta, 'comparisons': comparisons, 'bank7_vs_original_Oracle_posterior': analytic_bridge,
                'sum_in_original_branch_order_max_normalization_error': max_normalization_error,
                'sum_in_original_branch_order_nonunit_F64_rows': nonunit_rows,
                'probabilities_renormalized': False, 'oracle_mass_cache_entries': oracle._mass.cache_info().currsize,
                'oracle_value_cache_entries': oracle._value.cache_info().currsize})
        work['semantic_complete_rows'] = semantic_work['semantic_complete_rows']
        need(work['original_worlds'] == 16 and work['states'] == work['semantic_complete_rows'] == 8688
             and aggregate['public43_F64_words'] == 373584 and aggregate['mass33_F64_words'] == 286704
             and aggregate['bank9_F64_words'] == 78192 and work['outgoing_probability_words'] == 9449
             and work['oracle_posterior_calls'] == 8688, 'complete fixed population')
        need(work['model_representation_calls'] == semantic_work['semantic_physical_calls'], 'full original cache call accounting')
        need(work['checked_mm_calls'] == work['checked_mm_matmul_audits'] == arithmetic['AUDIT']['count'], 'both reference and matmul audit retained')
        for spec in original_pins:
            read(spec)
        guard()
        exact = all(value == 0 for key, value in aggregate.items() if key.endswith('_bitwise_mismatch_words'))
        status = 'COMPLETE_ALL_ORIGINAL_PRODUCER_WORDS_MATCH' if exact else 'COMPLETE_PRODUCER_NUMERIC_DIFFERENCES_OBSERVED'
        result = {'schema': 'hepta.producer.probability-replay.v1', 'status': status, 'source': p['source'],
            'protocol_sha256': args.protocol_sha256, 'work': dict(work), 'aggregate': dict(aggregate),
            'max_absolute_difference': max_difference, 'max_ULP_word_distance': max_ulp,
            'worlds': world_results, 'artifacts': artifacts, 'checked_mm_audit': arithmetic['AUDIT'],
            'checked_mm_dimensions': dict(matrix_dimensions),
            'observed_original_representation_and_probability_bytes_qualified': exact,
            'learned_B49_used_for_observation_probabilities': False,
            'probabilities_renormalized': False, 'new_model_hidden_Q_B_or_value_replay': False,
            'source_reduction_equal_to_Oracle_threshold_sum_for_all_inputs': False,
            'global_backend_equivalence_proved': False, 'physical_market_truth_proved': False,
            'First_Passage_Reset_or_financial_Call_Put_equivalence_proved': False,
            'NDU_recursive_objective_bridge_proved': False, 'production_eligible': False,
            'profile': {'Python': sys.version, 'NumPy': np.__version__, 'fenv_round': 0,
                'source_producer_Python': '3.14.4', 'same_full_producer_numeric_profile': False,
                'matrix_arithmetic': 'Original checked_mm transformed AST; explicit sum/einsum(optimize=False) plus original np.matmul audit; returns explicit reference'},
            'phase_cost_before_final_write': usage()}
        save(out/'RESULT.json', result)
        guard()
        print(canonical({'status': status, 'work': dict(work), 'aggregate': dict(aggregate)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work), 'no_retry': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**usage(), 'source': p['source'], 'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
