"""One fixed continuation-choice cover DP, with no NN, fitting or checkpoint."""
import time
ENTRY_WALL = time.monotonic()
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback
import zipfile

ANCHOR = 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
TERMINALS = (0, 4, 5)
WORK = {k: 0 for k in ('worlds', 'states', 'edges', 'archive_members_verified',
    'stored_KEEP_equations_checked', 'stored_fixed_B_equations_checked',
    'stored_value_validation_edge_terms', 'new_cover_optimal_DPs',
    'new_cover_state_equations', 'new_cover_edge_terms', 'source_membership_states',
    'M_states', 'new_NN_rows', 'new_RN_rows', 'optimizer_steps', 'new_checkpoints', 'new_worlds')}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(path):
    b = Path(path).read_bytes()
    return {'path': str(path), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def read(spec):
    need(set(spec) == {'path', 'bytes', 'sha256'}, 'complete input identity')
    b = Path(spec['path']).read_bytes()
    need(len(b) == spec['bytes'] and hashlib.sha256(b).hexdigest() == spec['sha256'], 'whole input byte binding')
    return b

def packed(f):
    return {'numerator_hex': format(f.numerator, 'x'), 'denominator_hex': format(f.denominator, 'x')}

def unpack(f):
    need(set(f) == {'numerator_hex', 'denominator_hex'}, 'exact rational encoding')
    return F(int(f['numerator_hex'], 16), int(f['denominator_hex'], 16))

def oldfraction(f):
    need(set(f) == {'numerator', 'denominator', 'display'}, 'stored oracle Fraction encoding')
    return F(int(f['numerator']), int(f['denominator']))

def dyadic(x):
    need(type(x) in (int, float) and math.isfinite(x), 'finite source scalar')
    return F.from_float(float(x))

def save(path, obj, compressed=False):
    b = (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if compressed:
        b = gzip.compress(b, mtime=0)
    with path.open('xb') as h:
        h.write(b)
    need(path.read_bytes() == b, 'complete saved bytes')
    return pin(path)

def guard():
    u = resource.getrusage(resource.RUSAGE_SELF)
    need(u.ru_utime+u.ru_stime < 9.5 and time.monotonic()-ENTRY_WALL < 19.5,
         'fixed scientific budget reserve; no retry')

def actvalue(g, edges, s, a, values, key):
    if a in TERMINALS:
        return dyadic(g['terminal'][s][a])
    row = edges[s][a-1]
    need(bool(row) and all(values[t] is not None for _, t, _ in row), 'complete continuation successors')
    WORK[key] += len(row)
    return sum((p*(values[t]-fee) for p, t, fee in row), F())

def run(plan, raw, out):
    need(plan['status'] == 'FROZEN_AFTER_REVIEW' and plan['model_sha256'] == ANCHOR, 'frozen original model diagnostic')
    need(pin(Path(__file__)) == plan['source'], 'this scientific source')
    save(out/'CLAIM.json', {'protocol_sha256': hashlib.sha256(raw).hexdigest(),
        'source': plan['source'], 'scope': plan['scope'], 'one_scientific_attempt': True})
    model_raw = read(plan['model_archive'])
    with zipfile.ZipFile(io.BytesIO(model_raw)) as z:
        need(len(z.namelist()) == len(set(z.namelist())), 'unique model archive members')
        full_model = z.read('ORIGINAL_KEEP.MODEL.json')
        need(hashlib.sha256(full_model).hexdigest() == ANCHOR, 'complete actual cce6 model bytes')
    oracle = json.loads(read(plan['stored_oracle']))
    need(isinstance(oracle, list) and len(oracle) == 16, 'complete old oracle vector roles')
    by_oracle = {w['world']: w for w in oracle}
    floor_obj = json.loads(gzip.decompress(read(plan['stored_floor'])))
    floor_worlds = floor_obj['worlds']; need(len(floor_worlds) == 16, 'complete prior fixed floor')
    by_floor = {w['world']: w for w in floor_worlds}
    prior = json.loads(read(plan['prior_value_result']))
    need(prior['status'] == plan['prior_value_result_status'], 'completed original value replay')
    prior_worlds = prior['worlds']; need(len(prior_worlds) == 16, 'complete prior value worlds')
    need(len(by_oracle) == len(by_floor) == 16, 'unique oracle/floor world names')
    world_results = []
    for wi, spec in enumerate(plan['world_archives']):
        guard()
        prior_w = prior_worlds[wi]
        need(prior_w['archive'] == spec, 'same complete original graph archive')
        need(prior_w['vector_files']['ORIGINAL/KEEP'] == plan['keep_values'][wi], 'same pre-bound complete KEEP vector')
        with zipfile.ZipFile(io.BytesIO(read(spec))) as z:
            need(len(z.namelist()) == len(set(z.namelist())), 'unique world archive members')
            manifest = json.loads(z.read('MEMBER_SHA256.json'))
            def member(name):
                b = z.read(name); m = manifest[name]
                need(m == {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}, 'whole world member')
                WORK['archive_members_verified'] += 1
                return b
            g = json.loads(member('GRAPH.json')); bindings = json.loads(member('BINDINGS.json'))
            world = bindings['label']; n = len(g['states'])
            need(world == prior_w['world'] and world in by_oracle and world in by_floor, 'fixed world identity')
            need(0 < n <= 4096 and g['schema'] == 'hepta-own-law-full-task-v1' and bindings['states'] == n, 'graph schema and extent')
            need(g['initial'] == 0 and sorted(g['order']) == list(range(n)), 'root and complete topological order')
            need(all(len(g[k]) == n for k in ('masks', 'terminal', 'edges')), 'graph array lengths')
            score_raw = member('ORIGINAL_KEEP_scores.f64le')
            action_raw = member('ORIGINAL_KEEP_actions.i64le')
            for name, b, shape, dtype in [('ORIGINAL_KEEP_scores.f64le', score_raw, [n, 6], '<f8'),
                                         ('ORIGINAL_KEEP_actions.i64le', action_raw, [n], '<i8')]:
                need(bindings['arrays'][name] == {'dtype': dtype, 'sha256': hashlib.sha256(b).hexdigest(), 'shape': shape}, 'captured array identity')
            need(len(score_raw) == 48*n and len(action_raw) == 8*n, 'complete captured array bytes')
            scores = list(struct.iter_unpack('<6d', score_raw))
            actions = [v[0] for v in struct.iter_unpack('<q', action_raw)]
            metadata = bindings['metadata']['ORIGINAL/KEEP']
            need(metadata['model_file']['sha256'] == ANCHOR and metadata['model_identity']['canonical_full_model_sha256'] == ANCHOR, 'actual model/capture provenance')
        stored = json.loads(gzip.decompress(read(prior_w['vector_files']['ORIGINAL/KEEP'])))
        need(stored['world'] == world and stored['policy'] == 'ORIGINAL/KEEP' and stored['model_sha256'] == ANCHOR,
             'stored full-value vector role')
        need(stored['action_sha256'] == hashlib.sha256(action_raw).hexdigest()
             and stored['state_order_sha256'] == g['state_order_sha256']
             and stored['laws'] == ['ORIGINAL_STORED_WEIGHTS', 'DIAGNOSTIC_EXACT_ROW_NORMALIZATION'], 'fixed original law and action/order')
        V = [unpack(v) for v in stored['values'][0]]
        U = [oldfraction(v) for v in by_oracle[world]['fixed_B']]
        floor_record = by_floor[world]; floor = [unpack(v) for v in floor_record['floor']]
        M = floor_record['M']; need(len(M) == len(set(M)) and all(type(s) is int and 0 <= s < n for s in M), 'fixed complete M subset')
        mset = set(M)
        need(len(V) == len(U) == len(floor) == n, 'all existing exact vector extents')
        rank = {s: k for k, s in enumerate(g['order'])}; edges = []
        terminals, continuations, covers, offsets = [], [], [], []
        for s in range(n):
            if s % 128 == 0: guard()
            mask = g['masks'][s]
            need(len(mask) == len(g['terminal'][s]) == 6 and len(g['edges'][s]) == 3
                 and all(type(m) is bool for m in mask), 'six legal action slots')
            legal = [a for a in range(6) if mask[a]]
            need(legal and all(math.isfinite(scores[s][a]) for a in legal), 'finite legal score words')
            ts = [a for a in TERMINALS if mask[a]]; cs = [a for a in (1, 2, 3) if mask[a]]
            need(ts, 'one legal terminal choice')
            tb = max(ts, key=lambda a: (scores[s][a], -a))
            c = max(cs, key=lambda a: (scores[s][a], -a)) if cs else None
            cover = sorted([tb]+([c] if c is not None else []))
            need(actions[s] == max(legal, key=lambda a: (scores[s][a], -a)) and actions[s] in cover,
                 'actual first-index KEEP is covered')
            rows = []
            for off, source in enumerate(g['edges'][s]):
                need(bool(source) == mask[off+1], 'exact continuation legality')
                row = []
                for pp, t, ff in source:
                    p, fee = dyadic(pp), dyadic(ff)
                    need(type(t) is int and 0 <= t < n and rank[t] > rank[s] and p >= 0, 'closed nonnegative DAG')
                    row.append((p, t, fee)); WORK['edges'] += 1
                if row: need(sum((p for p, _, _ in row), F()) > 0, 'nonempty positive-weight action')
                rows.append(row)
            edges.append(rows); terminals.append(tb); continuations.append(c)
            covers.append(cover); offsets.append(dyadic(scores[s][tb])-dyadic(g['terminal'][s][tb]))
            WORK['source_membership_states'] += 1
        R = [None]*n; witnesses = [None]*n
        for ix, s in enumerate(reversed(g['order'])):
            if ix % 128 == 0: guard()
            keep = actvalue(g, edges, s, actions[s], V, 'stored_value_validation_edge_terms')
            need(keep == V[s], 'stored KEEP exact Bellman equation')
            WORK['stored_KEEP_equations_checked'] += 1
            full_cover = [terminals[s]]+[a for a in (1, 2, 3) if g['masks'][s][a]]
            ub_values = {a: actvalue(g, edges, s, a, U, 'stored_value_validation_edge_terms') for a in full_cover}
            need(max(ub_values.values()) == U[s], 'stored fixed-B optimal Bellman equation')
            need(sorted(a for a, value in ub_values.items() if value == U[s]) == by_oracle[world]['fixed_B_argmax'][s], 'stored fixed-B argmax set')
            WORK['stored_fixed_B_equations_checked'] += 1
            restricted = {a: actvalue(g, edges, s, a, R, 'new_cover_edge_terms') for a in covers[s]}
            R[s] = max(restricted.values()); witnesses[s] = sorted(a for a, value in restricted.items() if value == R[s])
            need(V[s] <= R[s] <= U[s], 'nested policy-class value bounds')
            need(V[s] <= floor[s] <= U[s] and (s not in mset or floor[s] == U[s]), 'fixed prior target relative to baseline and oracle')
            WORK['new_cover_state_equations'] += 1
        WORK['new_cover_optimal_DPs'] += 1; WORK['worlds'] += 1; WORK['states'] += n; WORK['M_states'] += len(M)
        stopped_gap = [r-v for r, v in zip(R, V)]; ranking_gap = [u-r for u, r in zip(U, R)]
        target_failures = [s for s in range(n) if floor[s] > R[s]]
        record = {'world': world, 'states': n, 'model_sha256': ANCHOR, 'archive': spec,
            'score_sha256': hashlib.sha256(score_raw).hexdigest(), 'state_order_sha256': g['state_order_sha256'],
            'terminal_winners': terminals, 'continuation_winners': continuations, 'KEEP_actions': actions,
            'restricted_oracle_argmax': witnesses, 'restricted_oracle_values': [packed(x) for x in R],
            'free_stopping_upper_gaps': [packed(x) for x in stopped_gap],
            'additional_continuation_choice_gaps': [packed(x) for x in ranking_gap],
            'score_terminal_calibration_offsets': [packed(x) for x in offsets],
            'fixed_M': M, 'all_floor_unattainable_states_in_this_cover': target_failures,
            'floor_deficits': [{'state': s, 'deficit': packed(floor[s]-R[s]), 'in_M': s in mset} for s in target_failures]}
        output = save(out/(world+'.COVER_PRIVATE.json.gz'), record, True)
        world_results.append({'world': world, 'states': n, 'M_count': len(M), 'vector_file': output,
            'KEEP_root': packed(V[0]), 'restricted_root_upper': packed(R[0]), 'fixed_B_root_upper': packed(U[0]),
            'free_stopping_root_space': packed(R[0]-V[0]), 'continuation_choice_root_space': packed(U[0]-R[0]),
            'free_stopping_positive_states': sum(x > 0 for x in stopped_gap),
            'continuation_choice_positive_states': sum(x > 0 for x in ranking_gap),
            'floor_unattainable_states': target_failures,
            'M_unattainable_states': [s for s in target_failures if s in mset],
            'root_target_unattainable': 0 in target_failures})
    need({k: WORK[k] for k in plan['expected_counts']} == plan['expected_counts'], 'complete fixed work counters')
    groups = {}
    for group, selected in [('IID', world_results[:8]), ('OOD', world_results[8:]), ('ALL_SEEN', world_results)]:
        names = ('KEEP_root', 'restricted_root_upper', 'fixed_B_root_upper', 'free_stopping_root_space', 'continuation_choice_root_space')
        groups[group] = {name: packed(sum((unpack(w[name]) for w in selected), F())/len(selected)) for name in names}
        groups[group]['worlds'] = len(selected)
    guard()
    result = {'schema': 'hepta.fixed-continuation-choice-cover.v1', 'status': 'COMPLETE_EXACT_NESTED_COVER_DIAGNOSTIC',
        'protocol_sha256': hashlib.sha256(raw).hexdigest(), 'source': plan['source'], 'work': WORK,
        'worlds': world_results, 'groups': groups, 'all_seen_data': True,
        'fixed_continuation_cover_is_relaxation_of_actual_common_shift_only_if_rank_preserved': True,
        'shared_weight_realizability_proved': False, 'actual_checkpoint_created': False,
        'frozen_six_arm_training_protocol_changed': False, 'general_NDU_or_market_law_proved': False}
    save(out/'RESULT.json', result)
    return result

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--protocol', required=True); parser.add_argument('--protocol-sha256', required=True)
    a = parser.parse_args(); raw = Path(a.protocol).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == a.protocol_sha256, 'frozen protocol hash')
    p = json.loads(raw); out = Path(p['output']); out.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    def alarm(signum, frame): raise TimeoutError('fixed scientific emergency wall limit')
    signal.signal(signal.SIGALRM, alarm); signal.alarm(22)
    result = None; code = 1
    try:
        result = run(p, raw, out); code = 0
    except BaseException as e:
        save(out/'FAILURE.json', {'type': type(e).__name__, 'message': str(e), 'work': WORK, 'traceback': traceback.format_exc(), 'retry': False})
    finally:
        signal.alarm(0); u = resource.getrusage(resource.RUSAGE_SELF)
        save(out/'CHILD_COST.json', {'status': result['status'] if result else 'FAILED_RETAINED',
            'work': WORK, 'CPU_seconds_before_final_receipt': u.ru_utime+u.ru_stime,
            'wall_seconds_since_module_entry': time.monotonic()-ENTRY_WALL,
            'final_complete_waited_cost_owned_externally': True})
    print(json.dumps({'status': result['status'] if result else 'FAILED_RETAINED', 'work': WORK}), flush=True)
    return code

if __name__ == '__main__': sys.exit(main())
