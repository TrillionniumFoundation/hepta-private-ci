#!/usr/bin/env python3
"""Finite, read-only fit53 representation and optimal-action enclosure audit."""
from collections import Counter, defaultdict
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR
import hashlib
import json
import math
from pathlib import Path
import struct
import time

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parents[1]
DATA = WORK / 'runtime_wsp/native08-source-recovery/actual-run-20261204-v1'
DOWN = Context(prec=100, rounding=ROUND_FLOOR, Emin=-999999, Emax=999999)
UP = Context(prec=100, rounding=ROUND_CEILING, Emin=-999999, Emax=999999)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def words(raw, count):
    values = struct.unpack('<' + 'd' * count, bytes.fromhex(raw))
    assert len(values) == count and all(math.isfinite(x) for x in values)
    return list(values)


def f64(values):
    return struct.pack('<' + 'd' * len(values), *values)


def f32(values):
    return struct.pack('<' + 'f' * len(values), *values)


def point(value):
    d = Decimal.from_float(value) if isinstance(value, float) else Decimal(value)
    return d, d


ZERO, ONE, TWO = point(0), point(1), point(2)


def add(a, b):
    return DOWN.add(a[0], b[0]), UP.add(a[1], b[1])


def sub(a, b):
    return DOWN.subtract(a[0], b[1]), UP.subtract(a[1], b[0])


def mul(a, b):
    return (min(DOWN.multiply(x, y) for x in a for y in b),
            max(UP.multiply(x, y) for x in a for y in b))


def band(hexadecimal):
    lo, hi = words(hexadecimal, 2)
    assert lo <= hi
    return Decimal.from_float(lo), Decimal.from_float(hi)


def encoded_band(value):
    return [str(x) for x in value]


def add_left(values, initial=0.):
    total = initial
    for value in values:
        total = total + value
    return total


def contiguous_sum(values):
    if len(values) < 8:
        return add_left(values, -0.)
    lanes = list(values[:8])
    end = len(values) // 8 * 8
    for start in range(8, end, 8):
        for i in range(8):
            lanes[i] = lanes[i] + values[start + i]
    total = ((lanes[0] + lanes[1]) + (lanes[2] + lanes[3])) + ((lanes[4] + lanes[5]) + (lanes[6] + lanes[7]))
    return add_left(values[end:], total)


class EncoderInput:
    def __init__(self, model, public):
        self.model, self.public = model, public
        self.transitions = []
        for dt, drive in zip(public['duration'], public['drive']):
            rows = [t['matrix'] for t in model['core']['tables'] if t['dt'] == dt and t['drive'] == drive]
            assert len(rows) == 1
            self.transitions.append(rows[0])
        self.emissions = []
        for r in public['reliability']:
            noise = [[r, 1. - r], [1. - r, r]]
            pair = [[add_left([a[0] * model['confusion'][0][y],
                              a[1] * model['confusion'][1][y]]) for y in range(2)] for a in noise]
            self.emissions.append([pair[int(x > 0.)] for x in model['coordinates']])
        self.cache, self.future_cache = {}, {}

    def step(self, mass, tick):
        table = self.transitions[tick]
        return [add_left(mass[i] * table[i][j] for i in range(33)) for j in range(33)]

    def mass(self, state):
        history = tuple((o['observation_tick'], o['observation']) for o in state['history'])
        key = state['tick'], history
        if key in self.cache:
            return self.cache[key]
        values = [0.] * 33
        for sign in [-1., 1.]:
            pos = min(range(31), key=lambda i: abs(self.model['coordinates'][i] - sign * self.public['prior_distance']))
            values[pos] += .5
        for tick in range(state['tick']):
            values = self.step(values, tick)
            obs = [y for t, y in history if t == tick + 1]
            assert len(obs) <= 1
            if obs:
                values = [x * self.emissions[tick][i][obs[0]] for i, x in enumerate(values)]
                total = contiguous_sum(values)
                assert total > 0. and math.isfinite(total)
                values = [x / total for x in values]
        self.cache[key] = values
        return values

    def future(self, mass, tick, horizon):
        key = f64(mass), tick, horizon
        if key not in self.future_cache:
            future = list(mass)
            for t in range(tick, horizon):
                future = self.step(future, t)
            self.future_cache[key] = future
        return self.future_cache[key]

    def input(self, state):
        p, s = self.public, state
        mass = self.mass(s)
        bank = []
        for horizon in [min(s['tick'] + 1, 6), min(s['tick'] + 2, 6), 6]:
            future = self.future(mass, s['tick'], horizon)
            for threshold in [-.5, 0., .5]:
                bank.append(add_left(x for x, coord in zip(future, self.model['coordinates']) if coord > threshold))
        public = [s['tick'] / 6., s['budget'] / 3., s['elapsed'] / 9., s['charges'],
                  float(s['broken']), float(s['pending'] is not None),
                  0. if s['pending'] is None else (s['pending']['due_tick'] - s['tick']) / 2.,
                  float(s['last_symbol']), s['last_reliability'], p['latency_price'],
                  p['repair_price'], p['failure_probability']]
        for i in range(6):
            public.extend([p['duration'][i] / 2., p['reliability'][i], p['read_price'][i], p['read_delay'][i] / 2.])
        public.extend(float(x) for x in p['drive'])
        public.append(p['prior_distance'])
        assert len(public) == 43 and len(mass) == 33 and len(bank) == 9
        return public + mass + bank, bank


def optimal_enclosures(rows):
    values, qs, possible, unique = {}, {}, {}, {}
    for row in sorted(rows, key=lambda r: r['state']['tick'], reverse=True):
        i = row['native_state_index']
        reward = sub(mul(TWO, band(row['verifier_endpoint_f64_le_hex'])), ONE)
        q = {0: ZERO, 4: (reward[1].copy_negate(), reward[0].copy_negate()), 5: reward}
        for action in range(1, 4):
            edges = [edge for edge in row['branches'] if edge['action'] == action]
            assert bool(edges) == row['legal'][action]
            if edges:
                total = ZERO
                for edge in edges:
                    nxt = edge['next_native_state_index']
                    assert rows[nxt]['state']['tick'] == row['state']['tick'] + 1
                    p = band(edge['normalized_probability_f64_le_hex'])
                    fee = point(words(edge['fee_f64_le_hex'], 1)[0])
                    total = add(total, mul(p, sub(values[nxt], fee)))
                q[action] = total
        assert set(q) == {a for a in range(6) if row['legal'][a]}
        values[i] = max(v[0] for v in q.values()), max(v[1] for v in q.values())
        qs[i] = q
        possible[i] = {a for a, v in q.items() if v[1] >= values[i][0]}
        winners = [a for a, v in q.items() if all(a == b or v[0] > w[1] for b, w in q.items())]
        assert len(winners) <= 1
        unique[i] = winners[0] if winners else None
    return values, qs, possible, unique


def collisions(items, field):
    groups = defaultdict(list)
    for item in items:
        groups[(item['world'], item['keys'][field])].append(item)
    multiple = [g for g in groups.values() if len(g) > 1]
    different_direction, disjoint_actions, different_endpoint = [], [], []
    for group in multiple:
        for j, a in enumerate(group):
            for b in group[j + 1:]:
                if a['legal'] != b['legal']:
                    continue
                key = {'world': a['world'], 'states': [a['index'], b['index']]}
                if a['direction'] and b['direction'] and a['direction'] != b['direction']:
                    different_direction.append(key)
                if not a['possible'].intersection(b['possible']):
                    disjoint_actions.append(dict(key, possible=[sorted(a['possible']), sorted(b['possible'])]))
                if a['endpoint'][1] < b['endpoint'][0] or b['endpoint'][1] < a['endpoint'][0]:
                    different_endpoint.append(key)
    return {'unique_groups': len(groups), 'multi_groups': len(multiple),
            'states_in_multi_groups': sum(len(g) for g in multiple),
            'largest_group': max((len(g) for g in groups.values()), default=0),
            'opposite_certified_terminal_direction_pairs': len(different_direction),
            'disjoint_optimal_action_set_pairs': len(disjoint_actions),
            'disjoint_endpoint_band_pairs': len(different_endpoint),
            'opposite_direction_examples': different_direction[:8],
            'disjoint_action_examples': disjoint_actions[:8],
            'disjoint_endpoint_examples': different_endpoint[:8]}


def main():
    start = time.monotonic()
    binding = json.loads((ROOT / 'SOURCE_BINDING.json').read_text())
    assert digest((ROOT / 'PLAN.md').read_bytes()) == binding['plan_sha256']
    for name, wanted in binding['sources_and_inputs'].items():
        raw = (WORK / name).read_bytes()
        assert len(raw) == wanted['bytes'] and digest(raw) == wanted['sha256'], name
    model = json.loads((DATA / 'inputs/BASELINE_MODEL.json').read_text())
    assert model['fit'] == 53 and model['head_dimensions'] == [85, 48, 4]
    network = model['network']
    parameters = [x for row in network['w1'] for x in row] + network['b1'] + [x for row in network['w2'] for x in row] + network['b2']
    assert len(parameters) == 4324
    checkpoint = (DATA / 'inputs/base.safetensors').read_bytes()
    header_end = 8 + struct.unpack('<Q', checkpoint[:8])[0]
    header = json.loads(checkpoint[8:header_end])
    assert set(header) == {'__metadata__', 'network.f64'}
    assert header['network.f64']['dtype'] == 'F64' and header['network.f64']['shape'] == [4324]
    assert checkpoint[header_end:] == f64(parameters)
    items, summaries, mismatches, details = [], [], [], []
    for world, audit_name in [(0, '01-audit-0000.json'), (32, '02-audit-0032.json')]:
        public = json.loads((DATA / f'inputs/world_{world:04d}_PUBLIC.json').read_text())
        audit = json.loads((DATA / 'output' / audit_name).read_text())
        rows = audit['rows']
        assert [r['native_state_index'] for r in rows] == list(range(len(rows)))
        assert len(rows) == {0: 442, 32: 350}[world]
        encoder = EncoderInput(model, public)
        values, qs, possible, unique = optimal_enclosures(rows)
        counters = Counter()
        for row in rows:
            index, state = row['native_state_index'], row['state']
            x, predicted_bank = encoder.input(state)
            native_bank = words(row['bank_f64_le_hex'], 9)
            if f64(predicted_bank) != bytes.fromhex(row['bank_f64_le_hex']):
                mismatches.append({'world': world, 'state': index,
                                   'max_abs': max(abs(a-b) for a,b in zip(predicted_bank,native_bank)),
                                   'different_coordinates': sum(struct.pack('<d',a)!=struct.pack('<d',b) for a,b in zip(predicted_bank,native_bank))})
            hidden = words(row['hidden_f64_le_hex'], 49)
            assert hidden[-1] == 1.
            endpoint = band(row['verifier_endpoint_f64_le_hex'])
            direction = 5 if endpoint[0] > Decimal('.5') else 4 if endpoint[1] < Decimal('.5') else None
            baseline, candidate = row['baseline_action'], row['candidate_action']
            assert baseline in qs[index] and candidate in qs[index]
            category = 'continuation' if baseline in (1, 2, 3) else 'terminal_or_stop'
            counters['states'] += 1
            counters['baseline_' + category] += 1
            counters['unique_optimum'] += unique[index] is not None
            counters['baseline_certifiably_suboptimal'] += baseline not in possible[index]
            counters['candidate_certifiably_suboptimal'] += candidate not in possible[index]
            counters['baseline_' + category + '_certifiably_suboptimal'] += baseline not in possible[index]
            counters['candidate_' + category + '_certifiably_suboptimal'] += candidate not in possible[index]
            counters['baseline_terminal_direction_wrong'] += baseline in (4, 5) and direction is not None and baseline != direction
            counters['candidate_terminal_direction_wrong'] += candidate in (4, 5) and direction is not None and candidate != direction
            counters['terminal_swaps'] += bool(row['swapped'])
            counters['early_action_changes'] += baseline in (0, 1, 2, 3) and candidate != baseline
            items.append({'world': world, 'index': index, 'legal': row['legal'], 'possible': possible[index],
                          'endpoint': endpoint, 'direction': direction,
                          'keys': {'input_f64': f64(x), 'input_f32_round': f32(x),
                                   'hidden_f64': bytes.fromhex(row['hidden_f64_le_hex']),
                                   'hidden_f32_round': f32(hidden)}})
            details.append({'world': world, 'state': index, 'state_sha256': row['state_sha256'],
                            'tick': state['tick'], 'baseline_action': baseline, 'candidate_action': candidate,
                            'possible_optimal_actions': sorted(possible[index]), 'unique_certified_action': unique[index],
                            'optimal_value': encoded_band(values[index]),
                            'optimal_q': {str(a): encoded_band(v) for a,v in qs[index].items()},
                            'baseline_action_regret': encoded_band(sub(values[index], qs[index][baseline])),
                            'candidate_action_regret': encoded_band(sub(values[index], qs[index][candidate]))})
        summaries.append({'world': world, 'counts': dict(counters),
                          'root_optimal_value': encoded_band(values[0]),
                          'root_possible_optimal_actions': sorted(possible[0]),
                          'root_baseline_action': rows[0]['baseline_action'],
                          'root_candidate_action': rows[0]['candidate_action'],
                          'root_action_q': {str(a):encoded_band(v) for a,v in qs[0].items()},
                          'raw_mass_cache_entries': len(encoder.cache)})
    assert len(items) == 792
    collisions_by_domain = {field:collisions(items,field) for field in
                           ['input_f64','input_f32_round','hidden_f64','hidden_f32_round']}
    if mismatches:
        collisions_by_domain['input_f64']['exact_native_feature_claim_withheld'] = True
        collisions_by_domain['input_f32_round']['exact_native_feature_claim_withheld'] = True
    result = {'schema':'hepta.fit53-representation-audit.v1','plan_sha256':binding['plan_sha256'],
              'script_sha256':digest(Path(__file__).read_bytes()),'input_binding_sha256':digest((ROOT/'SOURCE_BINDING.json').read_bytes()),
              'fit':53,'network_words':4324,'metadata_parameter_count':model['parameter_count'],
              'core_raw_type':type(model['core']['raw']).__name__,
              'core_raw_count':len(model['core']['raw']) if model['core']['raw'] is not None else None,
              'core_physical_fields':sorted(model['core']['physical']),
              'native_states':792,'worlds':summaries,'bank_word_mismatch_states':len(mismatches),
              'bank_mismatches':mismatches,'collisions':collisions_by_domain,
              'new_native_executions':0,'gradient_steps':0,'candidate_weight_changes':0,
              'f32_fullforward_qualified':False,'unseen_generalization_measured':False,
              'optimality_scope':'outward enclosures over the retained two normalized finite DAGs only',
              'elapsed_seconds':time.monotonic()-start}
    for name,wanted in binding['sources_and_inputs'].items():assert digest((WORK/name).read_bytes())==wanted['sha256']
    result['inputs_unchanged']=True
    with (ROOT/'STATE_DIAGNOSTICS_V2.json').open('x') as stream:json.dump(details,stream,indent=2,sort_keys=True);stream.write('\n')
    result['state_diagnostics_sha256']=digest((ROOT/'STATE_DIAGNOSTICS_V2.json').read_bytes())
    with (ROOT/'RESULT_V2.json').open('x') as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write('\n')
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
