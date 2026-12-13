"""Post-evaluation policy feasibility only: no checkpoint edit or new native call."""
from collections import deque
from fractions import Fraction as F
from functools import lru_cache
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
SOURCE = Path('/workspace/scratch/764c601b28c4/analysis/ndu-cost-source')
PROOF = Path('/workspace/scratch/764c601b28c4/analysis/ndu-policy-proof')
EDIT = Path('/workspace/scratch/764c601b28c4/analysis/ndu-retention-edit')
FAILURES = (89, 136, 167)
LABELS = ('original', 'belief_only', 'q_only', 'joint', 'repair')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_gz(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def support(w, label=None):
    seen = {0}
    pending = deque([0])
    while pending:
        i = pending.popleft()
        actions = w.edges[i] if label is None else (w.actions[label][i],)
        for a in actions:
            for j, _, p, _ in w.edges[i].get(a, ()):
                assert p[0] > 0
                if j not in seen:
                    seen.add(j)
                    pending.append(j)
    return seen


def independent_replay(w, utility, e, labels):
    """Vertex-enumeration DP, no calls to World.value or World.delta inside DP."""
    @lru_cache(None)
    def val(label, i, c):
        if c >= 2 * e.S:
            return F(-1), F(-1)
        a = w.actions[label][i]
        if a in (0, 4, 5):
            return utility.affine(w.posterior[i], *utility.coefficients(a, c))
        bs = w.edges[i][a]
        return utility.mix([p for _, _, p, _ in bs], [val(label, j, c + fee) for j, fee, _, _ in bs])

    @lru_cache(None)
    def delta(new, old, i, c):
        direct = utility.minus(val(new, i, c), val(old, i, c))
        an, ao = w.actions[new][i], w.actions[old][i]
        if c >= 2 * e.S:
            return F(0), F(0)
        if an in (0, 4, 5) and ao in (0, 4, 5):
            bn, sn = utility.coefficients(an, c)
            bo, so = utility.coefficients(ao, c)
            coupled = utility.affine(w.posterior[i], bn - bo, sn - so)
        elif an == ao:
            bs = w.edges[i][an]
            coupled = utility.mix([p for _, _, p, _ in bs], [delta(new, old, j, c + fee) for j, fee, _, _ in bs])
        else:
            coupled = direct
        out = max(direct[0], coupled[0]), min(direct[1], coupled[1])
        assert out[0] <= out[1]
        return out

    checks = {'values': 0, 'deltas': 0}
    for label in labels:
        for i, c in w.domain:
            assert val(label, i, c) == w.value(label, i, c)
            checks['values'] += 1
            for old in ('belief_only', 'joint', 'repair'):
                assert delta(label, old, i, c) == w.delta(label, old, i, c)
                checks['deltas'] += 1
    return checks


def main():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    signal.alarm(60)
    start, cpu = time.perf_counter(), time.process_time()
    e = load_module('original_cost', SOURCE / 'evaluate.py')
    u = load_module('independent_utility', PROOF / 'independent_audit.py')
    responses = {label: read_gz(SOURCE / 'inputs' / (label + '.response.json.gz')) for label in e.LABELS}
    native_raw = (EDIT / 'native' / 'response.json.gz').read_bytes()
    assert sha(native_raw) == 'a92be607eff616ab8cbc6c46a597dd18c45467b5d381774881a0006a431ab994'
    native = json.loads(gzip.decompress(native_raw))
    result_raw = (HERE / 'RESULT.json').read_bytes()
    main_result = json.loads(result_raw)
    law_raw = (HERE / 'DERIVED_LAW.json.gz').read_bytes()
    assert sha(law_raw) == main_result['DERIVED_LAW.json.gz']['sha256']
    derived = json.loads(gzip.decompress(law_raw))
    counterexamples = json.loads((HERE / 'COUNTEREXAMPLES.json').read_bytes())
    results = []
    local = {i: {'state': i, 'laws': {}} for i in FAILURES}
    for law in ('stored_native', 'normalized_CTMC_fitted_decoder'):
        for wi in (0, 1):
            w = e.World(wi, responses, 20000, 200000)
            w.actions['joint'] = w.actions['combined']
            w.actions['repair'] = tuple(r['candidate_action'] for r in native['worlds'][wi]['rows'])
            if law != 'stored_native':
                law_rows = derived[wi]['rows']
                w.posterior = [e.probability(r['endpoint_f64_le_hex']) for r in law_rows]
                edges = []
                for r in law_rows:
                    group = {}
                    for b in r['branches']:
                        group.setdefault(b['action'], []).append((b['child'], b['fee_raw'],
                            e.probability(b['normalized_probability_f64_le_hex']), b['fee_f64_le_hex']))
                    edges.append(group)
                w.edges = edges
            fallback = list(w.actions['repair'])
            direct_call = list(w.actions['repair'])
            common_wait = list(w.actions['repair'])
            if wi == 1:
                for i in FAILURES:
                    assert fallback[i] == 4 and w.actions['belief_only'][i] == 3
                    fallback[i] = 3
                    direct_call[i] = 5
                    common_wait[i] = 1
            w.actions['robust_fallback_witness'] = tuple(fallback)
            w.actions['direct_call_witness'] = tuple(direct_call)
            w.actions['common_wait_witness'] = tuple(common_wait)
            witnesses = ('robust_fallback_witness', 'direct_call_witness', 'common_wait_witness')
            summary = {'law': law, 'world': wi, 'witnesses': {}, 'reachability': {}}
            for label in LABELS + witnesses:
                reach = support(w, label)
                summary['reachability'][label] = {'root_support_size': len(reach),
                    'failure_states_reached': sorted(set(FAILURES) & reach) if wi == 1 else []}
            summary['all_legal_root_support_size'] = len(support(w))
            assert len(support(w)) == w.n
            for label in witnesses:
                comparisons = {}
                for old in ('original', 'belief_only', 'joint', 'repair'):
                    ds = [w.delta(label, old, i, c) for i, c in w.domain]
                    comparisons[old] = {'root_delta': e.display(w.delta(label, old, 0, 0)),
                        'state_cost_zero': e.signs([w.delta(label, old, i, 0) for i in range(w.n)]),
                        'all_augmented_states': e.signs(ds),
                        'negative_states': sorted({i for (i, c), d in zip(w.domain, ds) if d[1] < 0})}
                summary['witnesses'][label] = {'root_value': e.display(w.value(label, 0, 0)), 'comparisons': comparisons,
                    'changes_relative_frozen_native': [{'state': i, 'from': old, 'to': new}
                        for i, (old, new) in enumerate(zip(w.actions['repair'], w.actions[label])) if old != new]}
            if wi == 1:
                for i in FAILURES:
                    state = w.rows[i]['state']
                    costs = sorted(c for j, c in w.domain if j == i)
                    repair_branches = w.edges[i][3]
                    assert len(repair_branches) == 1
                    child, fee, mass, word = repair_branches[0]
                    assert mass == e.ONE and w.actions['belief_only'][child] == 5
                    assert state['tick'] == 5 and w.rows[child]['state']['tick'] == 6
                    wait_branches = w.edges[i][1]
                    assert len(wait_branches) == 1
                    wait_child, wait_fee, wait_mass, _ = wait_branches[0]
                    assert wait_mass == e.ONE and w.actions['repair'][wait_child] == 5
                    data = {'posterior_s': e.display(w.posterior[i]), 'posterior_t_after_repair': e.display(w.posterior[child]),
                        'posterior_w_after_wait': e.display(w.posterior[wait_child]),
                        'posterior_s_minus_t': e.display(e.subtract(w.posterior[i], w.posterior[child])),
                        'repair_child': child, 'repair_fee_raw': fee, 'repair_fee_real': float(F(fee, e.S)),
                        'wait_child': wait_child, 'wait_fee_raw': wait_fee, 'wait_fee_real': float(F(wait_fee, e.S)),
                        'costs_raw': costs, 'cost_range': [0, float(F(max(costs), e.S))],
                        'baseline_root_support_contains_state': i in support(w, 'belief_only'),
                        'frozen_root_support_contains_state': i in support(w, 'repair'),
                        'values_cost_zero': {label: e.display(w.value(label, i, 0)) for label in LABELS},
                        'frozen_minus_baseline_cost_zero': e.display(w.delta('repair', 'belief_only', i, 0)),
                        'legal_actions': [a for a, yes in enumerate(w.rows[i]['legal']) if yes],
                        'common_action_tests': {}}
                    for a in data['legal_actions']:
                        # Single action followed by the frozen repaired suffix; no fitting, no checkpoint construction.
                        def qa(c):
                            if a in (0, 4, 5):
                                return w.terminal(i, a, c)
                            bs = w.edges[i][a]
                            return e.expectation([p for _, _, p, _ in bs],
                                [w.value('repair', j, c + f) for j, f, _, _ in bs])
                        dby = {}
                        for ref in ('belief_only', 'joint'):
                            ds = [e.subtract(qa(c), w.value(ref, i, c)) for c in costs]
                            # Exact coupling for identical terminal actions avoids false zero indeterminacy.
                            for k, c in enumerate(costs):
                                if a == w.actions[ref][i] and a in (0, 4, 5):
                                    ds[k] = e.ZERO
                            dby[ref] = {'all_nonnegative': all(d[0] >= 0 for d in ds),
                                'strict_negative_count': sum(d[1] < 0 for d in ds),
                                'minimum_lower': str(min(d[0] for d in ds)),
                                'maximum_upper': str(max(d[1] for d in ds)),
                                'cost_zero_delta': e.display(ds[0])}
                        data['common_action_tests'][a] = dby
                    # Continuous c range: repair->CALL minus PUT is affine in c,p_s,p_t.
                    corner = []
                    for c in (F(0), F(max(costs), e.S)):
                        for ps in w.posterior[i]:
                            for pt in w.posterior[child]:
                                corner.append((2 - c - F(fee, e.S)) * pt + (2 - c) * ps - 2 + c)
                    data['continuous_range_baseline_minus_put'] = e.display((min(corner), max(corner)))
                    waiting_minus_put, waiting_minus_baseline = [], []
                    for c in (F(0), F(max(costs), e.S)):
                        for pw in w.posterior[wait_child]:
                            for ps in w.posterior[i]:
                                waiting_minus_put.append((2 - c - F(wait_fee, e.S)) * pw + (2 - c) * ps - 2 + c)
                            for pt in w.posterior[child]:
                                waiting_minus_baseline.append((2 - c - F(wait_fee, e.S)) * pw - (2 - c - F(fee, e.S)) * pt)
                    data['continuous_range_wait_minus_put'] = e.display((min(waiting_minus_put), max(waiting_minus_put)))
                    data['continuous_range_wait_minus_baseline'] = e.display((min(waiting_minus_baseline), max(waiting_minus_baseline)))
                    assert min(waiting_minus_put) > 0 and min(waiting_minus_baseline) > 0
                    local[i]['laws'][law] = data
                    local[i]['full_state'] = state
                    local[i]['native_scores'] = list(struct.unpack('<6d', bytes.fromhex(native['worlds'][wi]['rows'][i]['candidate_scores_f64_le_hex'])))
                    local[i]['native_actions'] = {label: w.actions[label][i] for label in LABELS}
            summary['independent_vertex_replay'] = independent_replay(w, u, e, witnesses)
            results.append(summary)
    for i, item in local.items():
        admissible = None
        for data in item['laws'].values():
            here = {int(a) for a, comparisons in data['common_action_tests'].items()
                    if all(x['all_nonnegative'] for x in comparisons.values())}
            admissible = here if admissible is None else admissible & here
        item['common_actions_dominating_both_references_all_recorded_costs_both_laws'] = sorted(admissible)
        old = item['laws']['stored_native']['continuous_range_baseline_minus_put']
        new = item['laws']['normalized_CTMC_fitted_decoder']['continuous_range_baseline_minus_put']
        assert F(old['hi']) < 0 < F(new['lo'])
        item['strict_ranking_crosses_between_laws_over_entire_continuous_cost_range'] = True
        item['mixture_of_put_and_fixed_repair_suffix_cannot_dominate_both_references_in_both_laws'] = True
        # Terminal heads remain fixed in Q147-only updates: positive PUT exceeds negative CALL.
        assert item['native_scores'][4] > 0 > item['native_scores'][5]
        item['direct_call_impossible_by_continuation_head_only_edit_with_fixed_terminal_scores'] = True
        # A stronger local confidence-box certificate contains both environment posterior bands.
        laws = list(item['laws'].values())
        def hull(key):
            return min(F(x[key]['lo']) for x in laws), max(F(x[key]['hi']) for x in laws)
        ps, pw, pt = hull('posterior_s'), hull('posterior_w_after_wait'), hull('posterior_t_after_repair')
        maxcost = F(max(laws[0]['costs_raw']), e.S)
        assert all(x['costs_raw'] == laws[0]['costs_raw'] for x in laws)
        waitfee = F(laws[0]['wait_fee_raw'], e.S)
        repairfee = F(laws[0]['repair_fee_raw'], e.S)
        ds_put, ds_baseline = [], []
        for c in (F(0), maxcost):
            for q in pw:
                for p in ps:
                    ds_put.append((2 - c - waitfee) * q + (2 - c) * p - 2 + c)
                for p in pt:
                    ds_baseline.append((2 - c - waitfee) * q - (2 - c - repairfee) * p)
        assert min(ds_put) > 0 and min(ds_baseline) > 0
        item['local_rectangular_hull_certificate'] = {
            'posterior_s': e.display(ps), 'posterior_w': e.display(pw), 'posterior_t': e.display(pt),
            'cumulative_cost_interval': ['0', str(maxcost)],
            'wait_minus_put': e.display((min(ds_put), max(ds_put))),
            'wait_minus_baseline': e.display((min(ds_baseline), max(ds_baseline))),
            'scope': 'This three-posterior local rectangle, not arbitrary all-state transition laws.'}
    output = {'schema': 'hepta.ndu-two-law-policy-feasibility.v1',
        'frozen_candidate_sha256': main_result['frozen_candidate_sha256'],
        'candidate_edited': False, 'checkpoint_constructed': False, 'new_native_calls': 0, 'new_model_calls': 0,
        'interpretation': 'Post-evaluation exact policy-space witnesses; no held-out weight-realizability or generalization claim.',
        'new_environment_result_sha256': sha(result_raw), 'script_sha256': sha(Path(__file__).read_bytes()),
        'counterexamples': list(local.values()), 'worlds': results,
        'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.perf_counter() - start}
    assert sha((EDIT / 'native' / 'response.json.gz').read_bytes()) == sha(native_raw)
    assert output['cpu_seconds'] < 60 and output['wall_seconds'] < 60
    (HERE / 'ROBUST_POLICY_ANALYSIS.json').write_text(json.dumps(output, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'cpu_seconds': output['cpu_seconds'], 'wall_seconds': output['wall_seconds'],
        'common_actions': {i: x['common_actions_dominating_both_references_all_recorded_costs_both_laws'] for i, x in local.items()},
        'worlds': results}, indent=2))


if __name__ == '__main__':
    main()
