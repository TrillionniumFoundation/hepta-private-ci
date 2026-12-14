"""Independent actual-native identity, affine head, and two-law exact NDU audit.

No solver, candidate modification, or model/native invocation. Utility evaluation
uses simplex vertex enumeration and derives actions from the actual native scores.
"""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EDIT = Path('/workspace/scratch/764c601b28c4/analysis/ndu-two-law-edit')
PROOF = Path('/workspace/scratch/764c601b28c4/analysis/ndu-policy-proof')
OLD_PLAN = Path('/workspace/scratch/119312d02645/wsp_q147_compiler_20261204/PLAN.json')
NAMES = ('original', 'belief_only', 'joint', 'v1', 'v2')
S = 1 << 32
ZERO = (F(0), F(0))
EXPECTED_CANDIDATE = 'ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd'
EXPECTED_NATIVE = 'bf3318de1d6fa702c4e59ec17343eafad7914f9d496c85ec65f0b84f976ce56c'
EXPECTED_CHANGES = [(1, 46, 4, 3), (1, 67, 4, 3), (1, 89, 4, 1), (1, 136, 4, 1), (1, 167, 4, 1)]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def show(x):
    return {'lo': str(x[0]), 'hi': str(x[1]), 'display': [float(x[0]), float(x[1])]}


def iv(x):
    return F(x['lo']), F(x['hi'])


def counts(intervals):
    xs = list(intervals)
    return {'strict_positive': sum(x[0] > 0 for x in xs), 'exact_zero': sum(x == ZERO for x in xs),
        'strict_negative': sum(x[1] < 0 for x in xs), 'indeterminate': sum(x[0] <= 0 <= x[1] and x != ZERO for x in xs),
        'nonnegative': sum(x[0] >= 0 for x in xs), 'all_nonnegative': all(x[0] >= 0 for x in xs), 'total': len(xs)}


def changes(a, b, path=()):
    assert type(a) is type(b), path
    if isinstance(a, dict):
        assert set(a) == set(b), path
        return [p for k in a for p in changes(a[k], b[k], path + (k,))]
    if isinstance(a, list):
        assert len(a) == len(b), path
        return [p for i, (x, y) in enumerate(zip(a, b)) for p in changes(x, y, path + (i,))]
    if isinstance(a, float):
        return [path] if struct.pack('<d', a) != struct.pack('<d', b) else []
    return [] if a == b else [path]


def main():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    signal.alarm(60)
    started, cpu = time.perf_counter(), time.process_time()
    upath = PROOF / 'independent_audit.py'
    spec = importlib.util.spec_from_file_location('independent_exact_utility', upath)
    u = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)
    planraw = (EDIT / 'PLAN.json').read_bytes(); plan = json.loads(planraw)
    compile_result = read(EDIT / 'output' / 'RESULT.json')
    assert compile_result['plan_sha256'] == sha(planraw)
    assert compile_result['script_sha256'] == plan['script_sha256'] == sha((EDIT / 'compile_repair.py').read_bytes())
    assert sha((EDIT / 'POLICY_WITNESS_AT_FREEZE.json').read_bytes()) == plan['policy_witness_sha256']
    inputs = {}
    for key, pin in plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], key
        inputs[key] = raw
    env_plan = read(HERE / 'PLAN.json'); env_result = read(HERE / 'RESULT.json')
    env_audit = read(HERE / 'INDEPENDENT_AUDIT.json')
    assert env_result['plan_sha256'] == sha((HERE / 'PLAN.json').read_bytes())
    assert env_audit['result_sha256'] == sha((HERE / 'RESULT.json').read_bytes()) and env_audit['status'] == 'PASS'
    env_inputs = {}
    for key, pin in env_plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], key
        env_inputs[key] = raw
    assert sha(env_inputs['environment_reference']) == plan['environment_reference_sha256']
    derived_raw = (HERE / 'DERIVED_LAW.json.gz').read_bytes()
    assert sha(derived_raw) == env_result['DERIVED_LAW.json.gz']['sha256']
    derived = json.loads(gzip.decompress(derived_raw))
    old_details_raw = (HERE / 'DETAILS.json.gz').read_bytes()
    assert sha(old_details_raw) == env_result['DETAILS.json.gz']['sha256']
    old_details = json.loads(gzip.decompress(old_details_raw))
    candidate_raw = (EDIT / 'output' / 'CANDIDATE_APPROVED.json').read_bytes()
    assert sha(candidate_raw) == EXPECTED_CANDIDATE == compile_result['candidate_sha256']
    candidate = json.loads(candidate_raw); joint_model = json.loads(inputs['joint_model'])
    changed = changes(joint_model, candidate)
    assert len(changed) == compile_result['changed_q_words'] == 39
    for p in changed:
        assert (len(p) == 4 and p[:2] == ('network', 'w2') and p[2] in range(3)) or \
               (len(p) == 3 and p[:2] == ('network', 'b2') and p[2] in range(3)), p
    oldpin = read(OLD_PLAN)['inputs']['original_model']
    original_raw = Path(oldpin['path']).read_bytes()
    assert len(original_raw) == oldpin['bytes'] and sha(original_raw) == oldpin['sha256']
    original_model = json.loads(original_raw)
    hidden_changes = [p for p in changes(original_model, joint_model)
        if not (len(p) >= 2 and p[:2] in (('network', 'w2'), ('network', 'b2')))]
    assert hidden_changes == []
    before = [F(v) for a in range(3) for v in joint_model['network']['w2'][a] + [joint_model['network']['b2'][a]]]
    after = [F(v) for a in range(3) for v in candidate['network']['w2'][a] + [candidate['network']['b2'][a]]]
    delta = [b - a for a, b in zip(before, after)]
    assert [str(v) for v in delta] == compile_result['exact_delta']
    assert sum(map(abs, delta)) == F(compile_result['delta_l1']) <= 128
    assert max(map(abs, delta)) == F(compile_result['delta_linf']) <= 16
    native_gz = (EDIT / 'native' / 'response.json.gz').read_bytes()
    assert sha(native_gz) == EXPECTED_NATIVE
    native_raw = gzip.decompress(native_gz); native = json.loads(native_raw)
    execution = read(EDIT / 'native' / 'EXECUTION.json')
    assert sha(native_raw) == execution['response_sha256'] and sha(native_gz) == execution['response_gzip_sha256']
    assert len(native_raw) == execution['response_bytes']
    assert native['candidate_sha256'] == execution['candidate_sha256'] == EXPECTED_CANDIDATE
    assert native['request_sha256'] == execution['request_sha256'] and execution['exit_code'] == 0
    assert native['original_sha256'] == sha(original_raw)
    assert execution['binary_sha256'] == '449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751'
    responses = {k: json.loads(gzip.decompress(env_inputs[k])) for k in ('original', 'belief_only')}
    responses['joint'] = json.loads(gzip.decompress(inputs['joint_response']))
    responses['v1'] = json.loads(gzip.decompress(env_inputs['repair_native_response']))
    responses['v2'] = native
    parent = responses['joint']
    for field in ('schema', 'source_identity', 'original_sha256', 'external_hidden_scores_or_graphs_accepted'):
        assert native[field] == parent[field], field
    assert native['external_hidden_scores_or_graphs_accepted'] is False
    assert len(native['worlds']) == 2
    native_actions = []; native_changes = []; gap_checks = []; max_score_error = F(0)
    rows_verified = 0; native_actions_verified = 0
    for wi, wid in enumerate(('0000', '0032')):
        rows = parent['worlds'][wi]['rows']; nr = native['worlds'][wi]['rows']
        assert len(rows) == len(nr) == (442, 350)[wi]
        assert native['worlds'][wi]['public_sha256'] == parent['worlds'][wi]['public_sha256']
        audit = json.loads(inputs['audit_' + wid])
        assert audit['checkpoint_sha256'] == sha(original_raw) and len(audit['rows']) == len(rows)
        assert audit['public_sha256'] == [parent['worlds'][wi]['public_sha256']]
        ar = []
        for i, (old, r, feature_record) in enumerate(zip(rows, nr, audit['rows'])):
            assert set(old) == set(r)
            for field in old:
                if field not in ('candidate_action', 'candidate_scores_f64_le_hex'):
                    assert r[field] == old[field], (wi, i, field)
            assert r['native_state_index'] == i
            rawstate = bytes.fromhex(r['state_key_hex'])
            assert sha(rawstate) == r['state_sha256'] and json.loads(rawstate) == r['state']
            assert feature_record['state_sha256'] == r['state_sha256']
            assert feature_record['state_key_hex'] == r['state_key_hex'] and feature_record['legal'] == r['legal']
            h = u.exact_float_words(feature_record['hidden_f64_le_hex'])
            assert len(h) == 49 and h[-1] == 1
            score = u.exact_float_words(r['candidate_scores_f64_le_hex'])
            oldscore = u.exact_float_words(old['candidate_scores_f64_le_hex'])
            for a in (0, 4, 5):
                assert bytes.fromhex(r['candidate_scores_f64_le_hex'])[8*a:8*a+8] == \
                    bytes.fromhex(old['candidate_scores_f64_le_hex'])[8*a:8*a+8]
            legal = [a for a, yes in enumerate(r['legal']) if yes]
            actual = max(legal, key=lambda a: (score[a], -a))
            assert actual == r['candidate_action']
            ar.append(actual); native_actions_verified += 1
            target = next((new for w, s, previous, new in EXPECTED_CHANGES if (w, s) == (wi, i)), old['candidate_action'])
            assert actual == target
            if actual != old['candidate_action']:
                native_changes.append((wi, i, old['candidate_action'], actual))
            exact_scores = list(oldscore)
            for a in (1, 2, 3):
                exact_scores[a] = sum((h[j] * after[(a - 1) * 49 + j] for j in range(49)), F(0))
                max_score_error = max(max_score_error, abs(exact_scores[a] - score[a]))
            assert max(legal, key=lambda a: (exact_scores[a], -a)) == actual
            best_terminal = max((a for a in (0, 4, 5) if a in legal), key=lambda a: (exact_scores[a], -a))
            cont = [a for a in (1, 2, 3) if a in legal]
            competitors = [best_terminal] + [a for a in cont if a != actual] if actual in cont else cont
            for a in competitors:
                g = exact_scores[actual] - exact_scores[a]
                assert g >= F(plan['margin'])
                gap_checks.append(g)
            rows_verified += 1
        native_actions.append(tuple(ar))
    assert native_changes == EXPECTED_CHANGES and rows_verified == 792 and len(gap_checks) == 651
    # Independent graph construction and utility DP. No source evaluator or
    # policy-witness action table supplies the actual v2 actions.
    details = []; summaries = []; value_count = delta_count = 0
    for law in ('stored_native', 'normalized_CTMC_fitted_decoder'):
        for wi in (0, 1):
            rows = parent['worlds'][wi]['rows']; n = len(rows)
            acts = {}
            for name in NAMES:
                assert len(responses[name]['worlds'][wi]['rows']) == n
                chosen = []
                for r in responses[name]['worlds'][wi]['rows']:
                    score = u.exact_float_words(r['candidate_scores_f64_le_hex'])
                    a = max((a for a, yes in enumerate(r['legal']) if yes), key=lambda a: (score[a], -a))
                    assert a == r['candidate_action']; chosen.append(a)
                acts[name] = tuple(chosen)
            assert acts['v2'] == native_actions[wi]
            edges = []; posterior = []
            for i, r in enumerate(rows):
                group = defaultdict(list)
                if law == 'stored_native':
                    pword = r['verifier_endpoint_f64_le_hex']
                    bs = [(b['action'], b['next_native_state_index'], b['fee_f64_le_hex'], b['normalized_probability_f64_le_hex']) for b in r['branches']]
                else:
                    lr = derived[wi]['rows'][i]
                    assert lr['state'] == i and lr['state_sha256'] == r['state_sha256']
                    pword = lr['endpoint_f64_le_hex']
                    bs = [(b['action'], b['child'], b['fee_f64_le_hex'], b['normalized_probability_f64_le_hex']) for b in lr['branches']]
                posterior.append(u.mass(pword))
                for a, j, fee_word, mass_word in bs:
                    fee, = u.exact_float_words(fee_word)
                    raw = round(fee * S)
                    mass = u.mass(mass_word)
                    assert mass[0] > 0 and rows[j]['state']['tick'] > r['state']['tick']
                    group[a].append((j, raw, mass))
                for a in (1, 2, 3):
                    assert bool(group.get(a)) == r['legal'][a]
                edges.append(group)
            domain = {(i, 0) for i in range(n)}; pending = list(domain)
            for i, c in pending:
                for bs in edges[i].values():
                    for j, fee, _ in bs:
                        if (j, c + fee) not in domain:
                            domain.add((j, c + fee)); pending.append((j, c + fee))
            assert len(domain) == (3010, 2209)[wi]
            assert domain == {(r['state'], r['cost_raw']) for r in old_details[wi]['rows']}
            ordered = sorted(domain, key=lambda x: (-rows[x[0]]['state']['tick'], x[0], x[1]))
            values = {}; diffs = {}
            for name in NAMES:
                for i, c in ordered:
                    a = acts[name][i]
                    if c >= 2 * S:
                        value = F(-1), F(-1)
                    elif a in (0, 4, 5):
                        value = u.affine(posterior[i], *u.coefficients(a, c))
                    else:
                        bs = edges[i][a]
                        value = u.mix([p for _, _, p in bs], [values[name, j, c + fee] for j, fee, _ in bs])
                    values[name, i, c] = value; value_count += 1
            comparisons = [('v2', old) for old in ('original', 'belief_only', 'joint', 'v1')] + [('v1', 'belief_only')]
            for new, old in comparisons:
                for i, c in ordered:
                    direct = u.minus(values[new, i, c], values[old, i, c])
                    an, ao = acts[new][i], acts[old][i]
                    if c >= 2 * S:
                        coupled = ZERO
                    elif an in (0, 4, 5) and ao in (0, 4, 5):
                        bn, sn = u.coefficients(an, c); bo, so = u.coefficients(ao, c)
                        coupled = u.affine(posterior[i], bn - bo, sn - so)
                    elif an == ao:
                        bs = edges[i][an]
                        coupled = u.mix([p for _, _, p in bs], [diffs[new, old, j, c + fee] for j, fee, _ in bs])
                    else:
                        coupled = direct
                    difference = max(direct[0], coupled[0]), min(direct[1], coupled[1])
                    assert difference[0] <= difference[1]
                    diffs[new, old, i, c] = difference; delta_count += 1
            if law != 'stored_native':
                for rec in old_details[wi]['rows']:
                    i, c = rec['state'], rec['cost_raw']
                    for name in ('original', 'belief_only', 'joint', 'v1'):
                        assert values[name, i, c] == iv(rec['values']['repair' if name == 'v1' else name])
                    assert diffs['v1', 'belief_only', i, c] == iv(rec['deltas']['repair-belief_only'])
            comparison_summaries = {}
            for new, old in comparisons:
                cs = {'state_cost_zero': counts(diffs[new, old, i, 0] for i in range(n)),
                    'all_augmented_states': counts(diffs[new, old, i, c] for i, c in domain),
                    'root_delta': show(diffs[new, old, 0, 0]),
                    'negative_states': sorted({i for i, c in domain if diffs[new, old, i, c][1] < 0})}
                if new == 'v2':
                    assert cs['all_augmented_states']['all_nonnegative'], (law, wi, old, cs)
                comparison_summaries[new + '-' + old] = cs
            assert diffs['v2', 'joint', 0, 0] == ZERO
            summaries.append({'law': law, 'world': wi, 'native_states': n, 'augmented_states': len(domain),
                'root_values': {name: show(values[name, 0, 0]) for name in NAMES},
                'comparisons': comparison_summaries})
            details.append({'law': law, 'world': wi, 'actions_from_native_scores': {k: list(v) for k, v in acts.items()},
                'rows': [{'state': i, 'cost_raw': c,
                    'values': {name: show(values[name, i, c]) for name in NAMES},
                    'deltas': {a + '-' + b: show(diffs[a, b, i, c]) for a, b in comparisons}}
                    for i, c in sorted(domain)]})
    raw_details = encode(details); packed = gzip.compress(raw_details, mtime=0)
    (HERE / 'V2_NATIVE_TWO_LAW_DETAILS.json.gz').write_bytes(packed)
    out = {'schema': 'hepta.ndu-v2-actual-native-two-law-independent-audit.v1', 'status': 'PASS',
        'candidate_sha256': EXPECTED_CANDIDATE, 'native_response_gzip_sha256': sha(native_gz),
        'native_response_raw_sha256': sha(native_raw), 'native_execution_sha256': sha((EDIT / 'native' / 'EXECUTION.json').read_bytes()),
        'plan_sha256': sha(planraw), 'environment_result_sha256': sha((HERE / 'RESULT.json').read_bytes()),
        'environment_independent_audit_sha256': sha((HERE / 'INDEPENDENT_AUDIT.json').read_bytes()),
        'derived_law_sha256': sha(derived_raw), 'script_sha256': sha(Path(__file__).read_bytes()),
        'independent_utility_script_sha256': sha(upath.read_bytes()),
        'actual_native_score_argmax_rows': native_actions_verified, 'all_row_graph_and_law_fields_unchanged': True,
        'terminal_score_words_unchanged': True, 'native_action_changes_relative_joint': native_changes,
        'changed_weight_paths': [list(p) for p in changed], 'changed_weight_words': len(changed),
        'only_first_three_continuation_head_rows_changed': True, 'frozen_hidden_features_preserved': hidden_changes == [],
        'exact_l1': str(sum(map(abs, delta))), 'exact_linf': str(max(map(abs, delta))),
        'action_margin_checks': len(gap_checks), 'required_margin': plan['margin'],
        'minimum_exact_frozen_feature_margin': str(min(gap_checks)), 'minimum_exact_frozen_feature_margin_display': float(min(gap_checks)),
        'maximum_exact_dot_vs_actual_native_score_error': str(max_score_error),
        'maximum_exact_dot_vs_actual_native_score_error_display': float(max_score_error),
        'exact_global_L1_optimality_proved': False, 'candidate_modified_by_this_audit': False,
        'new_native_calls_by_this_audit': 0, 'new_model_calls_by_this_audit': 0, 'solver_calls_by_this_audit': 0,
        'utility_values_checked': value_count, 'utility_differences_checked': delta_count,
        'worlds': summaries, 'details': {'path': 'V2_NATIVE_TWO_LAW_DETAILS.json.gz', 'bytes': len(packed),
            'sha256': sha(packed), 'raw_sha256': sha(raw_details)},
        'hidden_holdout': False, 'production_adoption': False,
        'scope': 'Two exposed laws on two fixed public worlds; actual native checkpoint feasibility and full-domain retention, no unseen-world generalization claim.',
        'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.perf_counter() - started}
    assert out['cpu_seconds'] < 60 and out['wall_seconds'] < 60
    assert sha((EDIT / 'output' / 'CANDIDATE_APPROVED.json').read_bytes()) == EXPECTED_CANDIDATE
    assert sha((EDIT / 'native' / 'response.json.gz').read_bytes()) == EXPECTED_NATIVE
    (HERE / 'V2_NATIVE_TWO_LAW_AUDIT.json').write_text(json.dumps(out, sort_keys=True, indent=2) + '\n')
    print(json.dumps({k: out[k] for k in ('status', 'candidate_sha256', 'native_action_changes_relative_joint',
        'changed_weight_words', 'action_margin_checks', 'minimum_exact_frozen_feature_margin_display',
        'maximum_exact_dot_vs_actual_native_score_error_display', 'utility_values_checked',
        'utility_differences_checked', 'cpu_seconds', 'wall_seconds', 'worlds')}, indent=2))


if __name__ == '__main__':
    main()
