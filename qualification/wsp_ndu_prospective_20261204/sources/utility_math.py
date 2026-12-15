"""No import of qualification evaluator: decode bits and enumerate simplex vertices."""
from collections import defaultdict
from fractions import Fraction as Q
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/764c601b28c4/analysis/ndu-cost-source')
SCALE = 2**32
ZERO = (Q(0), Q(0))
LABELS = ('original', 'belief_only', 'q_only', 'combined', 'switched')


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_float_words(raw_hex):
    raw = bytes.fromhex(raw_hex)
    assert len(raw) % 8 == 0
    out = []
    for k in range(0, len(raw), 8):
        word = int.from_bytes(raw[k:k+8], 'little')
        negative, exponent, fraction = word >> 63, (word >> 52) & 2047, word & (2**52-1)
        assert exponent != 2047
        significand = fraction if exponent == 0 else fraction + 2**52
        shift = -1074 if exponent == 0 else exponent - 1075
        value = Q(significand * 2**shift) if shift >= 0 else Q(significand, 2**(-shift))
        out.append(-value if negative else value)
    return tuple(out)


def mass(raw_hex):
    lo, hi = exact_float_words(raw_hex)
    ans = (max(Q(0), lo), min(Q(1), hi))
    assert 0 <= ans[0] <= ans[1] <= 1
    return ans


def vertices(bounds):
    n = len(bounds)
    found = set()
    for free in range(n):
        fixed = [j for j in range(n) if j != free]
        for ends in product((0, 1), repeat=n-1):
            v = [Q(0)]*n
            for j, end in zip(fixed, ends):
                v[j] = bounds[j][end]
            v[free] = 1-sum(v)
            if bounds[free][0] <= v[free] <= bounds[free][1]:
                found.add(tuple(v))
    assert found
    return found


def mix(bounds, values):
    polytope = vertices(bounds)
    return (min(sum(p*v[0] for p,v in zip(point, values)) for point in polytope),
            max(sum(p*v[1] for p,v in zip(point, values)) for point in polytope))


def coefficients(action, cost):
    if action == 0:
        return Q(max(-SCALE, -cost), SCALE), Q(0)
    high = Q(max(-SCALE, SCALE-cost), SCALE)
    if action == 4:
        return high, -1-high
    assert action == 5
    return Q(-1), 1+high


def affine(p, c, slope):
    endpoints = [c+slope*x for x in p]
    return min(endpoints), max(endpoints)


def minus(v, u):
    return v[0]-u[1], v[1]-u[0]


def read_interval(item):
    return Q(item['lo']), Q(item['hi'])


def main():
    start = time.perf_counter()
    raw_result = (HERE/'RESULT.json').read_bytes()
    result = json.loads(raw_result)
    for name, identity in result['source_manifest'].items():
        raw = (SOURCE/name).read_bytes()
        assert h(raw) == identity['sha256'] and len(raw) == identity['bytes'], name
    assert (HERE/'BASELINE_FAILURES.original.json').read_bytes() == (SOURCE/'COUNTEREXAMPLES.json').read_bytes()
    assert (HERE/'OLD_PYTHON_RESULT.original.json').read_bytes() == (SOURCE/'output/PYTHON_RESULT.json').read_bytes()
    compressed = (HERE/'DETAILS.json.gz').read_bytes()
    raw_details = gzip.decompress(compressed)
    assert h(compressed) == result['detail']['sha256']
    assert h(raw_details) == result['detail']['raw_sha256']
    details = json.loads(raw_details)
    responses = {k: json.loads(gzip.decompress((SOURCE/'inputs'/f'{k}.response.json.gz').read_bytes()))
                 for k in LABELS[:-1]}
    native, native_binding = None, None
    if len(sys.argv) > 1:
        assert len(sys.argv) == 2
        native_path = Path(sys.argv[1]).resolve()
        native_compressed = native_path.read_bytes()
        native_raw = gzip.decompress(native_compressed)
        native = json.loads(native_raw)
        execution_raw = (native_path.parent/'EXECUTION.json').read_bytes()
        execution = json.loads(execution_raw)
        assert h(native_compressed) == execution['response_gzip_sha256']
        assert h(native_raw) == execution['response_sha256'] and len(native_raw) == execution['response_bytes']
        model_raw = (native_path.parent.parent/'output/CANDIDATE_APPROVED.json').read_bytes()
        assert h(model_raw) == execution['candidate_sha256'] == native['candidate_sha256']
        assert native['request_sha256'] == execution['request_sha256']
        assert execution['exit_code'] == 0 and execution['native_process_invocations'] == 1
        assert native['source_identity'] == responses['combined']['source_identity']
        assert native['original_sha256'] == responses['combined']['original_sha256']
        assert native['external_hidden_scores_or_graphs_accepted'] is False
        native_binding = {'response_sha256': h(native_raw), 'response_gzip_sha256': h(native_compressed),
            'candidate_sha256': h(model_raw), 'execution_receipt_sha256': h(execution_raw),
            'binary_sha256_from_execution_receipt': execution['binary_sha256'],
            'request_sha256': native['request_sha256'], 'source_identity_preserved': True,
            'action_source': 'actual unmodified native reader response; independently checked score argmax'}
    checks = {'values': 0, 'pairwise_deltas': 0, 'selected_actions': 0,
              'certified_state_rankings': 0, 'root_equalities': 0,
              'original_failures_preserved': True, 'worlds': []}
    for wi in (0, 1):
        rows = responses['original']['worlds'][wi]['rows']
        n = len(rows)
        actions, probabilities, edges = {}, [], []
        for label in LABELS[:-1]:
            wr = responses[label]['worlds'][wi]['rows']
            assert len(wr) == n
            action = []
            for i, row in enumerate(wr):
                for field in ('state_key_hex', 'state_sha256', 'legal', 'branches', 'verifier_endpoint_f64_le_hex'):
                    assert row[field] == rows[i][field]
                assert h(bytes.fromhex(row['state_key_hex'])) == row['state_sha256']
                score = exact_float_words(row['candidate_scores_f64_le_hex'])
                selected = sorted((a for a, valid in enumerate(row['legal']) if valid), key=lambda a: (-score[a], a))[0]
                assert selected == row['candidate_action']
                action.append(selected)
            actions[label] = action
        for i, row in enumerate(rows):
            probabilities.append(mass(row['verifier_endpoint_f64_le_hex']))
            out = defaultdict(list)
            for branch in row['branches']:
                fee, = exact_float_words(branch['fee_f64_le_hex'])
                assert 0 <= fee <= 1
                fee_q = round(fee*SCALE)
                j = branch['next_native_state_index']
                assert rows[j]['state']['tick'] > row['state']['tick']
                out[branch['action']].append((j, fee_q, mass(branch['normalized_probability_f64_le_hex'])))
            for a, bs in out.items():
                assert row['legal'][a]
                vertices([p for _,_,p in bs])
            edges.append(out)
        domain = {(i,0) for i in range(n)}
        frontier = list(domain)
        for i,cost in frontier:
            for out in edges[i].values():
                for j,fee,_ in out:
                    state = (j,cost+fee)
                    if state not in domain:
                        domain.add(state); frontier.append(state)
        ordered = sorted(domain, key=lambda x: (-rows[x[0]]['state']['tick'],x[0],x[1]))
        values = {}

        def evaluate(label):
            for i,c in ordered:
                a = actions[label][i]
                if a in (0,4,5):
                    v = affine(probabilities[i], *coefficients(a,c))
                else:
                    bs = edges[i][a]
                    v = mix([p for _,_,p in bs],[values[label,j,c+fee] for j,fee,_ in bs])
                values[label,i,c] = v

        deltas = {}

        def evaluate_difference(new, old):
            for i,c in ordered:
                v = minus(values[new,i,c],values[old,i,c])
                an,ao = actions[new][i],actions[old][i]
                if an in (0,4,5) and ao in (0,4,5):
                    bn,sn = coefficients(an,c); bo,so = coefficients(ao,c)
                    d = affine(probabilities[i],bn-bo,sn-so)
                elif an == ao:
                    bs = edges[i][an]
                    d = mix([p for _,_,p in bs],[deltas[new,old,j,c+fee] for j,fee,_ in bs])
                else:
                    d = v
                overlap = max(v[0],d[0]),min(v[1],d[1])
                assert overlap[0] <= overlap[1]
                deltas[new,old,i,c] = overlap

        for label in LABELS[:-1]:
            evaluate(label)
        evaluate_difference('combined','belief_only')
        cost_by_i = defaultdict(list)
        for i,c in domain:
            cost_by_i[i].append(c)
        switch = []
        for i in range(n):
            ds = [deltas['combined','belief_only',i,c] for c in cost_by_i[i]]
            if min(d[0] for d in ds) >= 0:
                chosen = 'combined'
            else:
                assert max(d[1] for d in ds) <= 0
                chosen = 'belief_only'
            switch.append(actions[chosen][i])
            assert details[wi]['policy_switch_certificates'][i]['winner'] == chosen
            checks['certified_state_rankings'] += 1
        if native is None:
            actions['switched'] = switch
        else:
            native_world = native['worlds'][wi]
            assert native_world['public_sha256'] == responses['combined']['worlds'][wi]['public_sha256']
            assert len(native_world['rows']) == n
            native_actions = []
            for i,(nr,oldrow) in enumerate(zip(native_world['rows'], responses['combined']['worlds'][wi]['rows'])):
                assert set(nr) == set(oldrow)
                for field in oldrow:
                    if field not in ('candidate_action', 'candidate_scores_f64_le_hex'):
                        assert nr[field] == oldrow[field], (wi,i,field)
                score = exact_float_words(nr['candidate_scores_f64_le_hex'])
                chosen = max((a for a,valid in enumerate(nr['legal']) if valid),key=lambda a:(score[a],-a))
                assert chosen == nr['candidate_action'] == switch[i]
                native_actions.append(chosen)
            actions['switched'] = native_actions
        for k in LABELS:
            assert details[wi]['actions'][k] == actions[k]
            checks['selected_actions'] += n
        evaluate('switched')
        for old in ('original','belief_only','combined'):
            evaluate_difference('switched',old)
        assert {(r['state'],r['cost_raw']) for r in details[wi]['rows']} == domain
        for record in details[wi]['rows']:
            i,c = record['state'],record['cost_raw']
            for label in LABELS:
                assert read_interval(record['values'][label]) == values[label,i,c]
                checks['values'] += 1
            for new,old in [('combined','belief_only')]+[('switched',x) for x in ('original','belief_only','combined')]:
                assert read_interval(record['deltas'][new+'-'+old]) == deltas[new,old,i,c]
                if new == 'switched':
                    assert deltas[new,old,i,c][0] >= 0
                checks['pairwise_deltas'] += 1
        assert deltas['switched','combined',0,0] == ZERO
        checks['root_equalities'] += 1
        old_zero = [i for i in range(n) if deltas['combined','belief_only',i,0][1] < 0]
        old_aug = [(i,c) for i,c in domain if deltas['combined','belief_only',i,c][1] < 0]
        changed = [i for i in range(n) if actions['switched'][i] != actions['combined'][i]]
        assert changed == ([],[46,67])[wi]
        assert len(old_aug) == (0,10)[wi]
        assert old_zero == ([],[46,67])[wi]
        checks['worlds'].append({'world':wi,'native_states':n,'augmented_states':len(domain),
            'changed_states':changed,'old_negative_states':old_zero,'old_negative_augmented_count':len(old_aug),
            'switched_all_nonnegative_against_original_belief_and_combined':True})
    checks.update({'schema':'hepta.ndu-policy-switch-independent-audit.v1',
        'result_sha256':h(raw_result),'independent_ieee_decode':True,
        'independent_expectation_algorithm':'all vertices of interval box intersected with exact unit simplex',
        'imported_source_evaluator':False,'probability_midpoints_used':False,
        'seconds':time.perf_counter()-start,'status':'PASS'})
    if native_binding is not None:
        checks['schema'] = 'hepta.ndu-native-policy-independent-audit.v1'
        checks['native_binding'] = native_binding
        checks['replacement_actions_taken_from_actual_native_response'] = True
        checks['new_native_calls_by_audit'] = 0
    assert checks['seconds'] < 60
    for name, identity in result['source_manifest'].items():
        assert h((SOURCE/name).read_bytes()) == identity['sha256']
    name = 'INDEPENDENT_AUDIT.json' if native is None else 'NATIVE_NDU_AUDIT.json'
    (HERE/name).write_text(json.dumps(checks,sort_keys=True,indent=2)+'\n')
    print(json.dumps(checks,indent=2))


if __name__ == '__main__':
    main()
