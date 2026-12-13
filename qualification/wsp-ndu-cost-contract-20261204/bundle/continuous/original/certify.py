"""All-real-cost certificate on previously audited native finite policies."""
import argparse
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import resource
import struct
import sys
import time

S = 2**32
ZERO = F(0), F(0)
MAX_KNOTS_STATE = 65536
MAX_KNOTS_WORLD = 262144
MAX_EVALUATIONS = 1048576


def need(condition, text):
    if not condition:
        raise ValueError(text)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def f64(raw):
    data = bytes.fromhex(raw)
    need(len(data) % 8 == 0, 'F64 word width')
    values = struct.unpack('<'+'d'*(len(data)//8), data)
    need(all(math.isfinite(x) for x in values), 'finite native words')
    return tuple(F(x) for x in values)


def fee_q32(raw):
    x, = f64(raw)
    need(0 <= x <= 1, 'fee domain')
    q, r = divmod(x.numerator*S, x.denominator)
    return q + int(2*r > x.denominator or (2*r == x.denominator and q % 2))


def expectation(probabilities, values):
    vertices = set()
    for pivot in range(len(probabilities)):
        others = [j for j in range(len(probabilities)) if j != pivot]
        for ends in itertools.product((0, 1), repeat=len(others)):
            point = [F(0)]*len(probabilities)
            for j, end in zip(others, ends):
                point[j] = probabilities[j][end]
            point[pivot] = 1-sum(point)
            if probabilities[pivot][0] <= point[pivot] <= probabilities[pivot][1]:
                vertices.add(tuple(point))
    need(bool(vertices), 'nonempty simplex box')
    return (min(sum(p*v[0] for p, v in zip(vertex, values)) for vertex in vertices),
            max(sum(p*v[1] for p, v in zip(vertex, values)) for vertex in vertices))


def terminal(action, cost):
    if action == 0:
        return F(max(-S, -cost), S), F(0)
    need(action in (4, 5), 'terminal action domain')
    k = F(max(0, 2*S-cost), S)
    return (F(-1), k) if action == 5 else (k-1, -k)


def affine(p, intercept, slope):
    v = [intercept+slope*x for x in p]
    return min(v), max(v)


def controls():
    # Endpoints alone are insufficient when an interior kink is omitted.
    hinge = lambda x: max(F(0), x)
    crossing = lambda c: 2*hinge(1-c)-hinge(2-c)
    need(crossing(F(0)) == crossing(F(2)) == 0 and crossing(F(1)) == -1,
         'interior negative knot control')
    for cost in [0, S//2, S, 3*S//2, 2*S, 3*S]:
        p = F(3, 4)
        call = affine((p, p), *terminal(5, cost))[0]
        put = affine((p, p), *terminal(4, cost))[0]
        need(call-put == F(max(0, 2*S-cost), S)*(2*p-1), 'terminal sign identity')
        need(call-put >= 0, 'all-cost terminal refinement')
    need(expectation([(F(1, 3), F(2, 3)), (F(1, 3), F(2, 3))], [ZERO, ZERO]) == ZERO,
         'shared zero expectation')
    for a, b in [(F(0), F(1)), (F(1), F(2))]:
        c = (2*a+b)/3
        need(crossing(c) == ((b-c)*crossing(a)+(c-a)*crossing(b))/(b-a), 'segment affinity')
    return {'status':'PASS', 'interior_knot_negative_control':True,
            'terminal_sign_cost_points':6, 'shared_zero':True, 'interpolation_segments':2}


def certify_world(world, stream, prefix):
    rows = world['rows'];n = len(rows)
    actions = {'baseline':[], 'candidate':[]};edges = [];posterior = []
    for i, row in enumerate(rows):
        need(row['native_state_index'] == i, 'native state order')
        state_bytes = bytes.fromhex(row['state_key_hex'])
        need(sha(state_bytes) == row['state_sha256'] and json.loads(state_bytes) == row['state'], 'state identity')
        for label in actions:
            scores = f64(row[label+'_scores_f64_le_hex'])
            selected = max((a for a in range(6) if row['legal'][a]), key=lambda a:(scores[a], -a))
            need(selected == row[label+'_action'], 'native argmax')
            actions[label].append(selected)
        posterior.append(f64(row['endpoint_f64_le_hex']))
        groups = {1:[], 2:[], 3:[]}
        for edge in row['branches']:
            j = edge['next_native_state_index'];fee = fee_q32(edge['fee_f64_le_hex'])
            need(fee == edge['fee_q32'] and rows[j]['state']['tick'] > row['state']['tick'], 'DAG and fee')
            groups[edge['action']].append((j, fee, f64(edge['probability_f64_le_hex'])))
        for a in groups:
            need(bool(groups[a]) == row['legal'][a], 'complete legal graph')
        edges.append(groups)
    order = sorted(range(n), key=lambda i:(rows[i]['state']['tick'], i), reverse=True)
    knots = {label:[None]*n for label in actions}
    for label in actions:
        for i in order:
            k = {0, 2*S};a = actions[label][i]
            if a == 0:
                k.add(S)
            elif a in (1, 2, 3):
                for j, fee, _ in edges[i][a]:
                    k.update(x-fee for x in knots[label][j] if x >= fee)
            need(len(k) <= MAX_KNOTS_STATE and all(0 <= x <= 2*S for x in k), 'state knot cap')
            knots[label][i] = k
    common = [knots['baseline'][i] | knots['candidate'][i] for i in range(n)]
    need(all(len(k) <= MAX_KNOTS_STATE for k in common), 'common state knot cap')
    need(sum(map(len, common)) <= MAX_KNOTS_WORLD, 'world knot cap')
    evaluations = 0

    def charge():
        nonlocal evaluations
        evaluations += 1
        need(evaluations <= MAX_EVALUATIONS, 'cached evaluation cap')

    @lru_cache(None)
    def value(label, i, cost):
        charge()
        if cost >= 2*S:
            return F(-1), F(-1)
        a = actions[label][i]
        if a in (0, 4, 5):
            return affine(posterior[i], *terminal(a, cost))
        group = edges[i][a]
        return expectation([p for _, _, p in group], [value(label, j, cost+fee) for j, fee, _ in group])

    @lru_cache(None)
    def difference(i, cost):
        charge()
        if cost >= 2*S:
            return ZERO
        new, old = value('candidate', i, cost), value('baseline', i, cost)
        direct = new[0]-old[1], new[1]-old[0]
        a, b = actions['baseline'][i], actions['candidate'][i]
        if a in (0, 4, 5) and b in (0, 4, 5):
            bo, so = terminal(a, cost);bn, sn = terminal(b, cost)
            coupled = affine(posterior[i], bn-bo, sn-so)
        elif a == b:
            group = edges[i][a]
            coupled = expectation([p for _, _, p in group], [difference(j, cost+fee) for j, fee, _ in group])
        else:
            coupled = direct
        result = max(direct[0], coupled[0]), min(direct[1], coupled[1])
        need(result[0] <= result[1], 'nonempty coupled intersection')
        return result

    counts = {'knots':0, 'strict_negative':0, 'unresolved':0, 'exact_zero':0, 'strict_positive':0,
              'nonnegative_zero_lower':0}
    bad_states = set();unresolved_states = set();worst = None;minimum_lo = None;minimum_hi = None
    digest = hashlib.sha256()
    for i in range(n):
        for cost in sorted(common[i]):
            band = difference(i, cost);counts['knots'] += 1
            if band[1] < 0:
                counts['strict_negative'] += 1;bad_states.add(i)
            elif band[0] < 0:
                counts['unresolved'] += 1;unresolved_states.add(i)
            elif band == ZERO:
                counts['exact_zero'] += 1
            else:
                counts['strict_positive'] += int(band[0] > 0)
                counts['nonnegative_zero_lower'] += int(band[0] == 0)
            minimum_lo = band[0] if minimum_lo is None else min(minimum_lo, band[0])
            minimum_hi = band[1] if minimum_hi is None else min(minimum_hi, band[1])
            record = {'world':prefix, 'native_state_index':i, 'state_sha256':rows[i]['state_sha256'],
                      'cost_q32_units':cost, 'initial_cost':str(F(cost,S)), 'delta':[str(x) for x in band]}
            raw = encoded(record);stream.write(raw);digest.update(raw)
            if worst is None or band[1] < F(worst['delta'][1]):
                worst = record
    need(sum(v for k, v in counts.items() if k != 'knots') == counts['knots'], 'complete count partition')
    status = ('FAIL_CERTIFIED_COUNTEREXAMPLE' if counts['strict_negative'] else
              'UNKNOWN_ENCLOSURE' if counts['unresolved'] else 'PASS_ALL_REAL_INITIAL_COSTS')
    root = difference(0, 0)
    return {'status':status, 'states':n, 'counts':counts, 'cached_evaluations':evaluations,
            'strict_negative_states':len(bad_states), 'unresolved_states':len(unresolved_states),
            'all_knots_sha256':digest.hexdigest(), 'worst_upper_bound_witness':worst,
            'minimum_lower_endpoint':str(minimum_lo), 'minimum_upper_endpoint':str(minimum_hi),
            'root_delta':[str(x) for x in root], 'root_display':[float(x) for x in root],
            'cost_at_least_two':'exact zero policy difference',
            'finite_q32_context_contract_status_unchanged':world['accepted']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--seal', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args();start = time.monotonic()
    need(not sys.flags.optimize, 'assertions enabled')
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    seal = json.loads(args.seal.read_bytes())
    need(sha(Path(__file__).read_bytes()) == seal['source']['certify.py'], 'sealed program')
    execution_raw = (args.evidence/'EXECUTION.json').read_bytes()
    need(sha(execution_raw) == seal['execution_sha256'], 'sealed execution')
    execution = json.loads(execution_raw)
    need(execution['status'] == 'PASS' and len(execution['cases']) == 10, 'complete native evidence')
    for row in execution['cases']:
        raw = (args.evidence/row['response_path']).read_bytes()
        need(sha(raw) == row['response_sha256'] == seal['responses'][row['response_path']], 'sealed native response')
    args.out.mkdir(exist_ok=False, mode=0o700)
    result = {'schema':'hepta.continuous-initial-cost-certificate.v1', 'status':'RUNNING',
              'seal_sha256':sha(args.seal.read_bytes()), 'controls':controls(), 'cases':[],
              'new_forwards':0, 'new_worlds':0, 'optimizer_calls':0,
              'stronger_contract_does_not_replace_existing_finite_context_contract':True}
    try:
        for row in execution['cases']:
            response = json.loads((args.evidence/row['response_path']).read_bytes())
            values = []
            output = args.out/(row['name']+'.knots.jsonl.gz')
            with gzip.open(output, 'wb') as stream:
                for i, world in enumerate(response['quality']['worlds']):
                    values.append(certify_world(world, stream, str(i)))
            record = {'name':row['name'], 'law':row['law'], 'worlds':values,
                      'native_response_sha256':row['response_sha256'],
                      'complete_knots':{'path':output.name, 'sha256':sha(output.read_bytes()), 'bytes':output.stat().st_size}}
            if 'identity' in row['name']:
                need(all(x['status'] == 'PASS_ALL_REAL_INITIAL_COSTS' and x['counts']['exact_zero'] == x['counts']['knots'] for x in values), 'identity all-cost cancellation')
            result['cases'].append(record)
            (args.out/'RESULT.json').write_bytes(encoded(result))
            print(json.dumps({'case':row['name'], 'statuses':[v['status'] for v in values],
                              'knots':sum(v['counts']['knots'] for v in values),
                              'negative_knots':sum(v['counts']['strict_negative'] for v in values)}), flush=True)
        result['status'] = 'COMPLETE'
    except Exception as error:
        result.update(status='FAIL', error=repr(error))
    result['wall_seconds'] = time.monotonic()-start
    result['cpu_seconds'] = time.process_time()
    (args.out/'RESULT.json').write_bytes(encoded(result))
    print(json.dumps({'status':result['status'], 'wall_seconds':result['wall_seconds'],
                      'cpu_seconds':result['cpu_seconds'], 'cases':len(result['cases']), 'error':result.get('error')}))
    return 0 if result['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
