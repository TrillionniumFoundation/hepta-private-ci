"""One source-bound replay of public state topology and scalar F64 features.

Only the frozen initial/legal/due/successor/public-feature functions execute.
No Oracle, mass/bank calculation, model forward, graph value DP or edit runs.
"""
import time
ENTRY_WALL = time.monotonic()
import argparse
import ast
from collections import Counter
import copy
import ctypes
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import zipfile


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate JSON field')
            result[key] = value
        return result
    def bad(value):
        raise ValueError('nonfinite JSON field ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def read(pin):
    raw = Path(pin['path']).read_bytes()
    need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'complete pinned bytes: ' + pin['path'])
    return raw


def save(path, value):
    raw = (canonical(value) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, 'saved output readback')
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def same_word(left, right):
    return type(left) in (float, int) and type(right) in (float, int) and struct.pack('<d', left) == struct.pack('<d', right)


def selected(raw, label, names, constants, namespace):
    tree = ast.parse(raw, filename=label)
    body, found = [], set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            need(not node.decorator_list, 'no transformed/decorated scalar function')
            need(not any(isinstance(item, ast.MatMult) for item in ast.walk(node)), 'no omitted matrix-transform effect')
            body.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and all(isinstance(item, ast.Name) for item in node.targets):
            if any(item.id in constants for item in node.targets):
                ast.literal_eval(node.value)
                body.append(node)
    need(found == set(names), 'complete selected original scalar functions')
    code = ast.Module(body=body, type_ignores=[])
    exec(compile(code, label, 'exec'), namespace)
    return namespace


def usage():
    u = resource.getrusage(resource.RUSAGE_SELF)
    return {'whole_child_CPU_seconds': u.ru_utime + u.ru_stime,
            'wall_seconds_since_module_entry': time.monotonic() - ENTRY_WALL,
            'maxrss_KiB': u.ru_maxrss}


def guard():
    cost = usage()
    need(cost['whole_child_CPU_seconds'] < 18 and cost['wall_seconds_since_module_entry'] < 27,
         'fixed complete scalar replay budget')
    need(cost['maxrss_KiB'] < 750000, 'bounded resident scalar replay')


def branches(due):
    return [None] if due is None else [dict(failure=True, observation_tick=due)] + [
        dict(observation=y, observation_tick=due) for y in (0, 1)]


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--protocol', required=True)
    args.add_argument('--protocol-sha256', required=True)
    args = args.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, 'complete frozen protocol identity')
    p = parse(raw)
    need(p['status'] == 'FROZEN_AFTER_STATIC_PEER' and p['budget'] == {'combined_CPU_seconds': 20, 'wall_seconds': 30},
         'fixed reviewed source-bound scalar replay')
    need(read(p['source']) == Path(__file__).read_bytes(), 'actual scientific source')
    out = Path(p['output']); out.mkdir(parents=True, exist_ok=False)
    work = Counter(new_neural_forwards=0, new_hidden_forwards=0, new_RN_neural_replays=0,
                   new_policy_DP=0, new_optimal_DP=0, new_Oracle_calls=0, new_mass_or_bank_calls=0,
                   new_worlds=0, parameter_candidates=0, original_worlds=0, state_keys_checked=0,
                   masks_checked=0, public_feature_F64_words_checked=0, stored_edges_checked=0,
                   scalar_successor_calls=0, terminal_successor_checks=0)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('scalar replay wall guard')))
    signal.setitimer(signal.ITIMER_REAL, 28)
    resource.setrlimit(resource.RLIMIT_CPU, (19, 20))
    try:
        import numpy as np
        need(np.__version__ == '2.3.5' and sys.byteorder == 'little' and sys.float_info.mant_dig == 53,
             'declared local F64 construction profile')
        need(ctypes.CDLL(None).fegetround() == 0, 'FE_TONEAREST scalar profile')
        sources = parse(read(p['original_sources']))
        root = Path(p['original_sources']['path']).parent
        originals = {}
        for item in sources['original_files']:
            full = root / item['path']
            originals[item['path']] = read({'path': str(full), 'bytes': item['bytes'], 'sha256': item['sha256']})
            work['original_source_files_bound'] += 1
        for item in p['execution_chain']:
            read(item)
        legacy_spec, task_spec = sources['semantic_sources']['legacy_task'], sources['semantic_sources']['joint_task']
        common = {'np': np, 'Path': Path, 'copy': copy}
        legacy = selected(originals[legacy_spec['path']], legacy_spec['path'], {'public_features'}, set(), dict(common))
        ctx = selected(originals[task_spec['path']], task_spec['path'],
                       {'validate_public', 'initial', 'legal', 'due_request', 'successor', 'public_features'},
                       {'SCHEMA', 'ACTIONS'}, dict(common, legacy_public_features=legacy['public_features']))
        need('Oracle' not in ctx and 'NumpyPolicy' not in ctx and ctx['SCHEMA'] == 'joint-current-at-due-fixed-deadline-v1',
             'only original causal scalar functions in execution namespace')
        saved_input = parse(read(p['original_input_protocol']))
        export = parse(read(saved_input['export']))
        exported = {item['member']: item for item in export['files']}
        tables, jobs = {}, {}
        for domain in ('IID', 'OOD'):
            tables[domain] = parse(read(p['world_tables'][domain]))
            jobs[domain] = parse(read(p['jobs'][domain]))
            need(jobs[domain]['original_sources']['sha256'] == p['original_sources']['sha256'], 'actual job source seal')
            need(jobs[domain]['world_table']['sha256'] == p['world_tables'][domain]['sha256'], 'actual sampled table seal')
            need(jobs[domain]['fit'] == 11 and jobs[domain]['domain'] == domain, 'original fit11 partition')
        result_rows = []
        need(saved_input['archive_order'] == p['archive_order'] and len(p['archive_order']) == 16, 'same original16 order')
        for wi, name in enumerate(p['archive_order']):
            guard()
            domain, table_row = ('IID', wi) if wi < 8 else ('OOD', wi - 8)
            record = exported['original/' + name]
            actual_pin = {'path': str(Path(saved_input['original_directory']) / name), 'bytes': record['bytes'], 'sha256': record['sha256']}
            with zipfile.ZipFile(io.BytesIO(read(actual_pin))) as archive:
                need(len(archive.namelist()) == len(set(archive.namelist())), 'unique original members')
                members = {key: archive.read(key) for key in archive.namelist()}
            index = parse(members['MEMBER_SHA256.json'])
            need(set(members) == set(index) | {'MEMBER_SHA256.json'}, 'complete original member seal')
            for key, identity in index.items():
                need({'bytes': len(members[key]), 'sha256': sha(members[key])} == identity, 'original member identity')
            graph = parse(members['GRAPH.json']); binding = parse(members['BINDINGS.json'])
            need(binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == p['anchor_sha256'], 'actual model anchor')
            public = graph['public']
            sampled = tables[domain][table_row]
            schedule = {key: value for key, value in public.items() if key not in ('id', 'packets', 'packet_sha256')}
            need(canonical(public) == canonical(sampled['public']) and sha(canonical(schedule).encode()) == sampled['schedule_sha256'],
                 'original table row, not a newly generated world')
            ctx['validate_public'](public)
            initial = ctx['initial'](public)
            pending, mapping = [initial], {}
            while pending:
                state = pending.pop(); key = canonical(state)
                if key in mapping:
                    continue
                need(len(mapping) < jobs[domain]['state_cap'], 'original complete graph state cap')
                mapping[key] = state
                if len(mapping) % 128 == 0:
                    guard()
                for action, legal in enumerate(ctx['legal'](public, state)):
                    if not legal or action in (0, 4, 5):
                        continue
                    due = ctx['due_request'](public, state, action)
                    for completion in branches(due):
                        pending.append(ctx['successor'](public, state, action, completion))
                        work['scalar_successor_calls'] += 1
            keys, states = list(mapping), list(mapping.values())
            need(keys == graph['keys'] and canonical(states) == canonical(graph['states']), 'complete ordered original source state closure')
            need(sha(canonical(keys).encode()) == graph['state_order_sha256'], 'ordered original state digest')
            lookup = {key: i for i, key in enumerate(keys)}
            need(graph['initial'] == lookup[canonical(initial)], 'original initial identity')
            order = sorted(range(len(states)), key=lambda i: states[i]['tick'])
            need(order == graph['order'], 'original stable topological order')
            need(len(graph['masks']) == len(graph['edges']) == len(states), 'complete discrete arrays')
            raw_x = members['X.f64le']
            need(len(raw_x) == len(states) * 85 * 8 and binding['arrays']['X.f64le']['sha256'] == sha(raw_x)
                 and binding['arrays']['X.f64le']['dtype'] == '<f8'
                 and binding['arrays']['X.f64le']['shape'] == [len(states), 85], 'complete source X85 array')
            regenerated_public, original_public = hashlib.sha256(), hashlib.sha256()
            for i, state in enumerate(states):
                if i % 128 == 0:
                    guard()
                need(not state['terminal'] and 0 <= state['tick'] <= 6, 'graph contains only preterminal decision states')
                need(all(0 <= item['source_tick'] < item['observation_tick'] <= state['tick'] for item in state['history']),
                     'current-at-due completed observation history only')
                mask = ctx['legal'](public, state)
                need(mask == graph['masks'][i], 'complete original six-action legality')
                feature = np.asarray(ctx['public_features'](public, state), dtype='<f8')
                need(feature.shape == (43,) and np.isfinite(feature).all(), '43 public F64 features')
                expected = raw_x[i*680:i*680 + 344]
                need(feature.tobytes() == expected, 'all original public-prefix words, including charges column3')
                regenerated_public.update(feature.tobytes()); original_public.update(expected)
                work['public_feature_F64_words_checked'] += 43
                work['state_keys_checked'] += 1; work['masks_checked'] += 1
                for action in (0, 4, 5):
                    after = ctx['successor'](public, state, action)
                    need(after['terminal'] and after['pending'] is None and after['submitted'] == (None if action == 0 else action-4),
                         'terminal action is STOP/SUBMIT, not a financial Call/Put channel')
                    need(all(after[key] == state[key] for key in state if key not in ('terminal', 'submitted', 'pending')),
                         'terminal actions have no unseen time, charges or history effect')
                    work['terminal_successor_checks'] += 1; work['scalar_successor_calls'] += 1
                for action in (1, 2, 3):
                    outgoing = graph['edges'][i][action-1]
                    if not mask[action]:
                        need(outgoing == [], 'illegal continuation has no outgoing edges')
                        continue
                    due = ctx['due_request'](public, state, action)
                    completions = branches(due)
                    need(len(outgoing) == len(completions), 'failure/y0/y1 original branch order and extent')
                    for bi, (completion, edge) in enumerate(zip(completions, outgoing)):
                        probability, target, fee = edge
                        need(type(target) is int and 0 <= target < len(states), 'complete edge destination')
                        need(type(probability) in (int, float) and math.isfinite(probability) and probability >= 0,
                             'finite stored probability; not a recomputed law')
                        after = ctx['successor'](public, state, action, completion)
                        need(target == lookup[canonical(after)] and after['tick'] == state['tick']+1, 'actual causal successor edge')
                        need(same_word(fee, float(after['charges'] - state['charges'])), 'scalar F64 fee word')
                        if bi == 0:
                            need(same_word(probability, 1.0 if due is None else public['failure_probability']), 'public fixed branch probability')
                        work['stored_edges_checked'] += 1; work['scalar_successor_calls'] += 1
            work['original_worlds'] += 1
            result_rows.append({'archive': actual_pin, 'domain': domain, 'table_row': table_row,
                                'states': len(states), 'state_order_sha256': graph['state_order_sha256'],
                                'replayed_public43_sha256': regenerated_public.hexdigest(),
                                'stored_public43_sha256': original_public.hexdigest(),
                                'all_state_keys_masks_edge_structure_fees_public_words_match': True,
                                'observation_branch_probability_values_recomputed': False})
        need(work['original_worlds'] == 16 and work['state_keys_checked'] == 8688 and
             work['public_feature_F64_words_checked'] == 373584, 'complete original population of selected states')
        guard()
        result = {'schema': 'hepta.producer.discrete-scalar-replay.v1', 'status': 'COMPLETE_ALL_ORIGINAL_DISCRETE_SCALAR_PATHS_MATCH',
                  'source': p['source'], 'protocol_sha256': args.protocol_sha256, 'work': dict(work), 'worlds': result_rows,
                  'profile': {'Python': sys.version, 'NumPy': np.__version__, 'fenv_round': 0, 'byteorder': sys.byteorder,
                              'source_producer_Python': '3.14.4', 'same_full_producer_numeric_profile': False,
                              'qualification': 'observed bitwise scalar-path replay only; no BLAS/tanh/exp equivalence theorem'},
                  'feature_order': ['public43', 'mass33', 'bank9'], 'public_charges_column': 3,
                  'new_mass_bank_probability_or_posterior_producer_qualification': False,
                  'observation_branch_probability_values_recomputed': False,
                  'new_model_hidden_Q_B_or_value_replay': False, 'physical_market_truth_proved': False,
                  'First_Passage_Reset_or_financial_Call_Put_equivalence_proved': False,
                  'production_eligible': False, 'phase_cost_before_final_write': usage()}
        save(out/'RESULT.json', result)
        guard()
        print(canonical({'status': result['status'], 'work': dict(work)}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'FAILURE.json', {'type': type(error).__name__, 'message': str(error), 'work': dict(work), 'no_retry': True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/'COMPLETE_COST.json', {**usage(), 'source': p['source'], 'protocol_sha256': args.protocol_sha256, 'work': dict(work)})


if __name__ == '__main__':
    main()
