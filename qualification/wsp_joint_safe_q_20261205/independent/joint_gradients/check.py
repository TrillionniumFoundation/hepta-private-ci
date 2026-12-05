"""Independent post-result exact aggregate audit; no producer imports, forwards or fitting."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import hashlib
import json
import time

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    started = time.perf_counter()
    raw_plan = (ROOT / 'PLAN.json').read_bytes()
    plan = json.loads(raw_plan)
    source = Path(__file__).read_bytes()
    assert sha(source) == plan['source_sha256']
    checks = 0
    documents, pins = {}, []

    def ck(value):
        nonlocal checks
        checks += 1
        assert value, checks

    def exact(value):
        n, d, e = int(value['numerator_hex'], 16), value['denominator_u64'], value['binary_exponent']
        ck(type(d) is int and d > 0 and type(e) is int)
        return F(n * 2**max(e, 0), d * 2**max(-e, 0))

    summaries = {}
    environment_rows = None
    for method, pin in plan['results'].items():
        path = Path(pin['path']); raw = path.read_bytes()
        ck(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'])
        pins.append((path, raw))
        x = json.loads(raw); documents[method] = x
        ck(x['method'] == method and x['status'] == 'COMPARISON_COMPLETED' and x['inputs_unchanged'])
        source_plan = path.parent.parent / 'PLAN.json'
        pb = source_plan.read_bytes(); pins.append((source_plan, pb)); ck(sha(pb) == x['plan_sha256'])
        ck(x['original_sha256'] == plan['original_sha256'] and x['environment_reference_sha256'] == plan['environment_reference_sha256'])
        ck(x['native_model_calls'] == 64 and x['linear_model_calls'] == x['ndu_model_calls'] == 32)
        ck(len(x['calls']) == 64 and Counter(c['kind'] for c in x['calls']) == {'linear': 32, 'ndu': 32})
        for i in range(32):
            for kind in ('linear', 'ndu'):
                selected = [c for c in x['calls'] if c['kind'] == kind and c['ordinals'] == [2*i, 2*i+1]]
                ck(len(selected) == 1)
                c = selected[0]
                ck(c['first_error'] is None and c['cleanup']['reaped'] and c['cleanup']['returncode'] == 0 and not c['cleanup']['errors'])
        ck([w['ordinal'] for w in x['worlds']] == list(range(64)))
        rows, ndus, natives, environment = [], [], [], []
        totals, failures, root_signs = Counter(), Counter(), {'linear': Counter(), 'ndu': Counter()}
        for w in x['worlds']:
            n = w['native_quality']; q = w['ndu_native_quality']; independent = w['ndu_independent']
            a = tuple(map(F, w['independent_root_gain']))
            b = tuple(map(F, independent['root_gain_exact']))
            native = tuple(F(n['root_gross_gain'][key]) for key in ('lo', 'hi'))
            ck(native[0] <= a[0] <= a[1] <= native[1])
            ck(b == tuple(exact(q['root_cost_only_ndu_gain'][key]) for key in ('lo', 'hi')) and b[0] <= b[1])
            for key in ('environment_graph_sha256', 'fee_conversion_sha256', 'policy_score_action_words_sha256', 'canonical_augmented_values_sha256'):
                ck(independent[key] == q[key])
            ck(q['public_sha256'] == n['public_sha256'] == w['public_sha256'])
            ck(q['native_states'] == independent['native_states'] == w['states'] == n['states_checked'] == n['states_enumerated'])
            ck(q['augmented_states'] == independent['augmented_states'])
            signs = w['independent_state_signs']
            ck(signs['negative'] + signs['unresolved'] + signs['nonnegative'] == w['states'])
            ck(n['accepted'] == n['all_state_gross_noninferiority'] == (n['certified_negative_states'] == n['unresolved_states'] == 0))
            for key, expected in [('all_augmented_states', q['augmented_states']), ('zero_cost_states', w['states'])]:
                c = independent[key]
                ck(c == q[key] and c['total'] == expected)
                ck(c['strict_positive'] + c['exact_zero'] + c['nonnegative_boundary'] == c['nonnegative'])
                ck(c['nonnegative'] + c['strict_negative'] + c['unresolved'] == c['total'])
                ck(c['all_nonnegative'] == (c['nonnegative'] == c['total']))
            ck(q['accepted'] == q['all_augmented_states']['all_nonnegative'])
            ck(w['actual_changed_actions'] == n['changed_actions'])
            totals.update(states=w['states'], augmented=q['augmented_states'], changed=w['actual_changed_actions'],
                independent_negative=signs['negative'], independent_unresolved=signs['unresolved'],
                native_negative=n['certified_negative_states'], native_unresolved=n['unresolved_states'],
                ndu_negative=q['all_augmented_states']['strict_negative'], ndu_unresolved=q['all_augmented_states']['unresolved'],
                ndu_c0_negative=q['zero_cost_states']['strict_negative'], ndu_c0_unresolved=q['zero_cost_states']['unresolved'])
            failures.update(item['kind'] for item in w['semantic_failures'])
            for key, value in [('linear', a), ('ndu', b)]:
                sign = 'positive' if value[0] > 0 else 'negative' if value[1] < 0 else 'zero' if value == (F(0), F(0)) else 'unresolved'
                root_signs[key][sign] += 1
            rows.append(a); ndus.append(b); natives.append(native)
            environment.append((w['public_sha256'], q['environment_graph_sha256'], q['fee_conversion_sha256'], w['states'], q['augmented_states']))
        if environment_rows is None:
            environment_rows = environment
        else:
            ck(environment == environment_rows)
        ck(totals['states'] == 29215 and totals['augmented'] == 199931 == x['ndu_augmented_states'])
        mapping = {'independent_negative': 'independent_negative_states', 'independent_unresolved': 'independent_unresolved_states',
            'native_negative': 'native_negative_states', 'native_unresolved': 'native_unresolved_states',
            'ndu_negative': 'ndu_negative_states', 'ndu_unresolved': 'ndu_unresolved_states',
            'ndu_c0_negative': 'ndu_zero_cost_negative_states', 'ndu_c0_unresolved': 'ndu_zero_cost_unresolved_states'}
        for total, name in mapping.items():
            ck(totals[total] == x[name])
        ck(failures['native_margin'] == x['native_margin_failures'])
        ck(failures['outside_certified_joint_safe_set'] == x['unsafe_actual_actions'])
        means = {}
        for label, values, name in [('linear', rows, 'independent_mean_gain'), ('ndu', ndus, 'ndu_mean_gain'), ('linear_native', natives, 'native_mean_gain')]:
            mean = tuple(sum((v[j] for v in values), F()) / 64 for j in range(2))
            ck(mean == tuple(map(F, x[name]))); means[label] = mean
        linear_ok = all(w['native_quality']['accepted'] for w in x['worlds']) and means['linear_native'][0] > 0
        linear_ok &= totals['independent_negative'] == totals['independent_unresolved'] == 0
        ndu_ok = totals['ndu_negative'] == totals['ndu_unresolved'] == 0 and means['ndu'][0] > 0
        ck(x['linear_value_guard_qualified'] == linear_ok and x['ndu_value_guard_qualified'] == ndu_ok)
        ck(x['value_guards_qualified'] == (linear_ok and ndu_ok))
        ck(x['native_mean_strict_positive'] == (means['linear_native'][0] > 0))
        ck(x['native_all_state_accepted'] == all(w['native_quality']['accepted'] for w in x['worlds']))
        target = x['selected_root']; ck(target['ordinal'] == 7 and target['action'] == 4 and target['state'] == 3164)
        ck(rows[7] == tuple(map(F, x['selected_root_gain'])) and ndus[7] == tuple(map(F, x['selected_root_ndu_gain'])))
        ck(x['exact_policy_improvement_lower_bound_verified'] == (rows[7][0] >= F(target['linear_lower'])))
        ck(x['ndu_improvement_lower_bound_verified'] == (ndus[7][0] >= F(target['ndu_c0_lower'])))
        ck(not x['serialized_margin_gate_passed'] and x['serialized_margin_violations'] > 0)
        ck(not x['external_safe_policy_certificate'] and not x['joint_finite_TRAIN_reference_qualified'])
        for key in ('production_adoption', 'full_runtime_owner_qualified', 'fresh64_accessed', 'blind256_accessed', 'candidate_selection_changed'):
            ck(x[key] is False)
        ck(x['new_draws'] == x['optimizer_calls'] == 0 and x['fixed_training_final_iterate'])
        summaries[method] = {'candidate_sha256': x['candidate_sha256'], 'totals': dict(totals), 'semantic_failure_kinds': dict(failures),
            'root_signs': {k: dict(v) for k, v in root_signs.items()},
            'means_exact': {k: list(map(str, v)) for k, v in means.items()},
            'means_display': {k: list(map(float, v)) for k, v in means.items()},
            'linear_value_guard_qualified': linear_ok, 'ndu_value_guard_qualified': ndu_ok,
            'serialized_margin_violations': x['serialized_margin_violations']}
    for path, raw in pins:
        ck(path.read_bytes() == raw)
    ck(Path(__file__).read_bytes() == source and (ROOT / 'PLAN.json').read_bytes() == raw_plan)
    result = {'status': 'PASS', 'checks': checks, 'source_sha256': sha(source), 'plan_sha256': sha(raw_plan),
        'scope': 'Independent compact-record exact aggregation and field consistency; no full graph or model recomputation',
        'post_result_audit': True, 'new_model_calls': 0, 'new_optimizers': 0, 'new_draws': 0,
        'results': summaries, 'wall_seconds': time.perf_counter() - started}
    with (ROOT / 'RESULT.json').open('x') as handle:
        json.dump(result, handle, indent=2, sort_keys=True); handle.write('\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
