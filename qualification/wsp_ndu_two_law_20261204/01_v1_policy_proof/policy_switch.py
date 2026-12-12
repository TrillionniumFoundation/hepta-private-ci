"""Exact, public-input-only policy switching qualification; no model invocation."""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
SOURCE = Path('/workspace/scratch/764c601b28c4/analysis/ndu-cost-source')
OUT = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def source_manifest():
    return {str(p.relative_to(SOURCE)): {'sha256': digest(p.read_bytes()), 'bytes': p.stat().st_size}
            for p in sorted(SOURCE.rglob('*')) if p.is_file()}


def positive_support(w, label):
    reached, pending = {0}, [0]
    for i in pending:
        a = w.actions[label][i]
        if a in (0, 4, 5):
            continue
        for j, _, mass, _ in w.edges[i][a]:
            if mass[1] > 0 and j not in reached:
                reached.add(j)
                pending.append(j)
    return reached


def main():
    start = time.perf_counter()
    before = source_manifest()
    plan = json.loads((SOURCE/'PLAN.json').read_bytes())
    for group in ('sources', 'inputs'):
        for name, pin in plan[group].items():
            assert before[name] == pin, name
    spec = importlib.util.spec_from_file_location('frozen_cost_eval', SOURCE/'evaluate.py')
    e = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e)
    responses = {k: json.loads(gzip.decompress((SOURCE/'inputs'/f'{k}.response.json.gz').read_bytes()))
                 for k in e.LABELS}
    worlds = [e.World(i, responses, plan['limits']['path_signatures'], plan['limits']['augmented_states'])
              for i in (0, 1)]
    result = {'schema': 'hepta.ndu-cost-policy-switch.v1',
              'source_commit': 'a73409d59', 'source_manifest': before,
              'selection_rule': 'choose combined if V_combined - V_belief lower >= 0 for every cost context of state; else choose belief if upper <= 0 for every context; otherwise fail',
              'research_objective_only': True, 'previously_exposed_stored_law': True,
              'hidden_evaluation': False, 'model_calls': 0, 'training_steps': 0,
              'new_native_calls': 0, 'production_admission': False,
              'weight_realizability_established_here': False, 'worlds': []}
    details = []
    for w in worlds:
        costs = defaultdict(list)
        for i, c in w.domain:
            costs[i].append(c)
        selected, certificates, changed = [], [], []
        for i in range(w.n):
            ds = [w.delta('combined', 'belief_only', i, c) for c in costs[i]]
            if all(d[0] >= 0 for d in ds):
                winner = 'combined'
            elif all(d[1] <= 0 for d in ds):
                winner = 'belief_only'
            else:
                raise AssertionError(('no cost-independent certified winner', w.index, i))
            selected.append(w.actions[winner][i])
            if selected[-1] != w.actions['combined'][i]:
                changed.append(i)
            certificates.append({'state': i, 'winner': winner,
                'worst_lower_combined_minus_belief': str(min(d[0] for d in ds)),
                'best_upper_combined_minus_belief': str(max(d[1] for d in ds)),
                'cost_contexts_raw': costs[i]})
        w.actions['switched'] = tuple(selected)
        summary = {'world': w.index, 'public_sha256': w.public_sha,
                   'native_states': w.n, 'augmented_states': len(w.domain),
                   'changed_states': changed, 'changed_actions': [
                       {'state': i, 'state_sha256': w.rows[i]['state_sha256'],
                        'before': w.actions['combined'][i], 'after': selected[i]}
                       for i in changed],
                   'cost_order_conflicts': 0, 'comparisons': {},
                   'root_value': e.display(w.value('switched', 0, 0)),
                   'original_retention_failure': {
                       'state_cost_zero': e.signs([w.delta('combined', 'belief_only', i, 0) for i in range(w.n)]),
                       'all_augmented_states': e.signs([w.delta('combined', 'belief_only', i, c) for i,c in w.domain])}}
        comparisons = [('switched', old) for old in ('original', 'belief_only', 'combined')]
        for new, old in comparisons:
            summary['comparisons'][old] = {
                'root_delta': e.display(w.delta(new, old, 0, 0)),
                'state_cost_zero': e.signs([w.delta(new, old, i, 0) for i in range(w.n)]),
                'all_augmented_states': e.signs([w.delta(new, old, i, c) for i,c in w.domain])}
            assert summary['comparisons'][old]['all_augmented_states']['all_nonnegative']
        assert w.delta('switched', 'combined', 0, 0) == e.ZERO
        summary['changed_states_root_support'] = {
            k: {'support_size': len(positive_support(w, k)),
                'changed_states_reachable': sorted(set(changed) & positive_support(w, k))}
            for k in e.LABELS}

        # Structural repair/terminal-switch certificate: no state index in its rule.
        structural = []
        for i in range(w.n):
            if w.actions['combined'][i] != 4 or w.actions['belief_only'][i] != 3:
                continue
            edges = w.edges[i][3]
            if len(edges) != 1:
                continue
            j, fee, mass, _ = edges[0]
            if mass != e.ONE or w.actions['belief_only'][j] != 5:
                continue
            cm = max(costs[i]); a = F(fee, e.S); c = F(cm, e.S)
            if cm + fee > 2*e.S:
                continue
            ps, pt = w.posterior[i], w.posterior[j]
            # Independent endpoints, not an assumed cross-state posterior identity.
            # D(c) = (2-c-a)*p_child + (2-c)*p_source - 2 + c.
            corners = [(2-cc-a)*pp1 + (2-cc)*pp0 - 2 + cc
                       for cc in (F(0), c) for pp0 in ps for pp1 in pt]
            lower, upper = min(corners), max(corners)
            if lower < 0:
                continue
            structural.append({'state': i, 'child': j, 'fee_raw': fee,
                'cost_upper_raw': cm, 'continuous_cost_range_gain': e.display((lower, upper)),
                'source_posterior': e.display(ps), 'child_posterior': e.display(pt),
                'posterior_identity_assumed': False,
                'cost_range': [0, cm], 'source_action': 4, 'replacement': 3,
                'successor_reference_action': 5})
        summary['structural_repair_candidates'] = structural
        assert [x['state'] for x in structural] == changed

        record = {'world': w.index, 'policy_switch_certificates': certificates,
                  'actions': {k: list(w.actions[k]) for k in (*e.LABELS, 'switched')},
                  'rows': []}
        for i, c in w.domain:
            record['rows'].append({'state': i, 'cost_raw': c,
                'values': {k: e.display(w.value(k, i, c)) for k in (*e.LABELS, 'switched')},
                'deltas': {new+'-'+old: e.display(w.delta(new, old, i, c))
                           for new, old in comparisons + [('combined', 'belief_only')]}})
        details.append(record)
        result['worlds'].append(summary)
    assert result['worlds'][0]['changed_states'] == []
    assert result['worlds'][1]['changed_states'] == [46, 67]
    assert result['worlds'][1]['original_retention_failure']['state_cost_zero']['strict_negative'] == 2
    assert result['worlds'][1]['original_retention_failure']['all_augmented_states']['strict_negative'] == 10
    after = source_manifest()
    assert before == after
    raw = encode(details)
    compressed = gzip.compress(raw, mtime=0)
    (OUT/'DETAILS.json.gz').write_bytes(compressed)
    (OUT/'BASELINE_FAILURES.original.json').write_bytes((SOURCE/'COUNTEREXAMPLES.json').read_bytes())
    (OUT/'OLD_PYTHON_RESULT.original.json').write_bytes((SOURCE/'output/PYTHON_RESULT.json').read_bytes())
    result['detail'] = {'sha256': digest(compressed), 'raw_sha256': digest(raw),
                        'bytes': len(compressed), 'raw_bytes': len(raw)}
    result['source_unchanged'] = True
    result['execution_seconds'] = time.perf_counter()-start
    assert result['execution_seconds'] < 60
    (OUT/'RESULT.json').write_bytes(encode(result))
    print(json.dumps({'result_sha256': digest((OUT/'RESULT.json').read_bytes()),
                      'seconds': result['execution_seconds'], 'worlds': result['worlds']}, indent=2))


if __name__ == '__main__':
    main()
