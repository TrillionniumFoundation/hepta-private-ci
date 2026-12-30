"""Fresh saved-data audit after executor replacement; no candidate or sqrt calls."""
import hashlib
import io
import json
import os
import tarfile
import traceback
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
S = 1 << 160
BATCHES = ((39001, 64), (39001, 4096), (39002, 64), (39002, 4096))
CHECKS, PROPS, SQUARES, STATES, ROOT_ROWS, PINS = [], [], [], [], [], []


def check(name, ok):
    CHECKS.append({'name': name, 'passed': bool(ok)})
    if not ok:
        raise ValueError(name)


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def read(name):
    p = ROOT / name
    with p.open('rb') as stream:
        before = os.fstat(stream.fileno()); b = stream.read(); after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    check('stable-read/' + name, all(getattr(before, k) == getattr(after, k) for k in fields) and len(b) == after.st_size)
    PINS.append({'path': name, **pin(b)})
    return b


def load(name):
    return json.loads(read(name))


def r(x):
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        raise ValueError('rational schema')
    n, d = int(x['numerator']), int(x['denominator'])
    if d <= 0 or max(abs(n).bit_length(), d.bit_length()) > 4096:
        raise ValueError('rational domain')
    return F(n, d)


def p(x):
    a, b = map(r, x)
    if a > b:
        raise ValueError('saved reversed interval')
    return a, b


def wire(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def meet(*xs):
    return max(x[0] for x in xs), min(x[1] for x in xs)


def inside(a, b):
    return a[0] <= b[0] <= b[1] <= a[1]


def signed_relation(x, y):
    return y[0] * (F(2) if x[0] >= 0 else F(7, 4)) == x[0] and y[1] * (F(7, 4) if x[1] >= 0 else F(2)) == x[1]


def display(x):
    with localcontext() as c:
        c.prec = 26
        return str(Decimal(x.numerator) / Decimal(x.denominator))


def walk(x, path=()):
    if isinstance(x, dict):
        if 'rectangle' in x:
            yield path, x
        for k, v in x.items():
            yield from walk(v, path + (k,))
    elif isinstance(x, list):
        for k, v in enumerate(x):
            yield from walk(v, path + (k,))


def at(x, path):
    for k in path:
        x = x[k]
    return x


def endpoint(x, probability, delta, name):
    t = probability * (1 - probability)
    check(name + '/input', r(x['p']) == probability and r(x['d']) == delta and r(x['t']) == t
          and r(x['h']) == 1 and r(x['beta']) == F(1, 4) and 0 <= probability <= 1 and -1 <= delta <= 1)
    a, b = p(x['weight_enclosure'])
    if t == 0 or delta == 0:
        check(name + '/zero', x['exact_zero_product'] is True and x['sqrt'] is None and (a, b) == (probability, probability))
        return a, b
    q = x['sqrt']; z = r(q['radicand']); n, d = z.numerator, z.denominator
    lo, hi = int(q['lower_word']), int(q['upper_word'])
    check(name + '/radicand', z == 1 + t * delta * delta and 1 <= z <= F(5, 4))
    check(name + '/words', 0 < lo and hi == lo + 1 and q['denominator_power_of_two'] == 160)
    low_ok, high_ok = lo * lo * d <= n * S * S, n * S * S < hi * hi * d
    check(name + '/integer-square-lower', low_ok)
    check(name + '/integer-square-upper', high_ok)
    check(name + '/flags', q['square_lower_verified'] == low_ok and q['square_upper_verified'] == high_ok
          and q['isqrt_calls'] == 1 and x['exact_zero_product'] is False)
    vl, vu = p(x['phi_enclosure']); dl, du = (hi, lo) if delta >= 0 else (lo, hi)
    check(name + '/signed-cross-products', vl * dl == delta * S and vu * du == delta * S)
    check(name + '/weight-equations', a == probability - t * vu / 4 and b == probability - t * vl / 4)
    SQUARES.append({'path': name, 'radicand': q['radicand'], 'lower_word': str(lo), 'upper_word': str(hi),
                    'integer_square_inequalities': [low_ok, high_ok]})
    return a, b


def propagation(row, previous, diffs, ranges, probability, name):
    radius = max(x[1] for x in ranges) - min(x[0] for x in ranges)
    check(name + '/input-domain', 0 <= radius <= 1 and 0 <= probability[0] <= probability[1] <= 1)
    check(name + '/input-binding', r(row['full_support_range']) == radius and p(row['probability']) == probability)
    check(name + '/actual-V3-parent', {k: v for k, v in row.items() if k not in
          ('rectangle', 'V3_returned_interval', 'legacy_dominance_scope')} == previous)
    rect = row['rectangle']; dl, du = ranges[0][0] - ranges[1][1], ranges[0][1] - ranges[1][0]
    check(name + '/complete-path-rectangle', p(rect['d_range']) == (dl, du) and -radius <= dl <= du <= radius
          and r(rect['h']) == 1 and rect['sqrt_precision_bits'] == 160)
    a = endpoint(rect['lower_corner'], probability[0], du, name + '/lower')
    b = endpoint(rect['upper_corner'], probability[1], dl, name + '/upper')
    raw, old_weights, weights = p(rect['raw_weight0_enclosure']), p(row['normalized_weight0']), p(rect['weight0_intersection'])
    check(name + '/raw', raw == (a[0], b[1]))
    check(name + '/weight-intersection', weights == meet(raw, old_weights, (F(0), F(1))) and 0 <= weights[0] <= weights[1] <= 1)
    check(name + '/raw-flags', rect['raw_numeric_dominance_required'] is False
          and rect['raw_lower_not_below_V3'] == (raw[0] >= old_weights[0]) and rect['raw_upper_not_above_V3'] == (raw[1] <= old_weights[1]))
    risk, oldrisk = p(rect['risk']), p(row['normalized_risk'])
    check(name + '/recorded-affine-extrema', risk == (
          min(w * diffs[0][0] + (1 - w) * diffs[1][0] for w in weights),
          max(w * diffs[0][1] + (1 - w) * diffs[1][1] for w in weights)))
    inverse, oldinv, previous_return = p(rect['inverse']), p(row['normalized']), p(row['V3_returned_interval'])
    final = p(rect['returned_intersection'])
    check(name + '/inverse-slope-relation', signed_relation(risk, inverse) and signed_relation(oldrisk, oldinv))
    check(name + '/final-intersection', final == meet(previous_return, inverse))
    flags = {'weight_lower_not_below_V3': weights[0] >= old_weights[0], 'weight_upper_not_above_V3': weights[1] <= old_weights[1],
             'risk_lower_not_below_V3': risk[0] >= oldrisk[0], 'risk_upper_not_above_V3': risk[1] <= oldrisk[1],
             'inverse_lower_not_below_V3': inverse[0] >= oldinv[0], 'inverse_upper_not_above_V3': inverse[1] <= oldinv[1],
             'returned_lower_not_below_V3': final[0] >= previous_return[0], 'returned_upper_not_above_V3': final[1] <= previous_return[1],
             'returned_lower_not_below_rectangle': final[0] >= inverse[0], 'returned_upper_not_above_rectangle': final[1] <= inverse[1]}
    check(name + '/ten-inclusions', all(flags.values()))
    flags.update({'weight_strictly_narrower': weights[0] > old_weights[0] or weights[1] < old_weights[1],
                  'risk_strictly_narrower': risk[0] > oldrisk[0] or risk[1] < oldrisk[1],
                  'inverse_strictly_narrower': inverse[0] > oldinv[0] or inverse[1] < oldinv[1],
                  'returned_strictly_narrower': final[0] > previous_return[0] or final[1] < previous_return[1],
                  'returned_equals_rectangle_inverse': final == inverse})
    check(name + '/saved-flags', flags == rect['dominance'])
    PROPS.append({'path': name, 'strict': flags['returned_strictly_narrower'], 'V3_input_record_exact': True})


def main():
    parents = {}
    for label, field, blob in [('v4_source', 'files', 'bccdb3596225b10ebfcfa269685cb7e4abce8f00'),
                               ('common_law', 'members', '82f2757123985d81f37760c04904a3645019783d'),
                               ('root_actual', 'files', '291fe1c57c6c9d8365d367d5be7218002e40e336')]:
        body = read(label + '.original.json')
        check('parent-Git/' + label, hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == blob)
        parents[label] = json.loads(body)
        for row in parents[label][field]:
            name = row.get('filename', row.get('name'))
            check('member-pin/' + label + '/' + name, pin(read(label + '/' + name)) == {k: row[k] for k in ('bytes', 'sha256')})
    config = load('v4_source/CONFIG.json'); body = read('common_law/originals/R349_EVIDENCE.original.tar.gz')
    check('old-archive-pin', pin(body) == config['archive_pin'])
    expected = {x['name']: x for x in config['archive_members']}; data = {}
    with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as archive:
        for m in archive:
            check('archive-member/' + m.name, m.isfile() and m.name in expected and m.name not in data
                  and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts and m.size <= 1048576)
            with archive.extractfile(m) as f:
                payload = f.read(m.size + 1)
            check('archive-pin/' + m.name, pin(payload) == {k: expected[m.name][k] for k in ('bytes', 'sha256')})
            data[m.name] = payload
    check('whole-archive', len(data) == len(expected) == 500 and sum(map(len, data.values())) == 2684716)
    index = json.loads(data['ARCHIVE_INDEX.json'])
    check('archive-index-coverage', len(index['files']) == 499 and {x['name'] for x in index['files']} == set(data) - {'ARCHIVE_INDEX.json'})
    for row in index['files']:
        check('index-pin/' + row['name'], pin(data[row['name']]) == row['expected'] == {k: row[k] for k in ('bytes', 'sha256')})
    result = load('root_actual/RESULT.json'); frozen = load('root_actual/ALL_NEW_BOUNDS_FROZEN.json')
    check('actual-success', result['complete'] is True and result['bound_rows_complete'] is True
          and result['first_error'] is None and not result['late_errors'] and result['adopt'] is False)
    check('actual-no-scientific-replay', all(v == 0 for v in result['calls'].values()))
    check('actual-before-after', result['source_before'] == result['source_after']
          and result['config_input'] == result['config_after'] and result['archive_before'] == result['archive_after'])
    for row in result['source_before']:
        name = Path(row['path']).name
        check('runtime-source/' + name, pin(read('v4_source/source/' + name)) == config['source_pins'][name]
              == {k: row[k] for k in ('bytes', 'sha256')})
    for name, row in result['output_snapshot'].items():
        check('output-pin/' + name, pin(read('root_actual/' + name)) == {k: row[k] for k in ('bytes', 'sha256')})
    check('freeze-before-truth', frozen['batches'] == result['batches'] and frozen['old_true_comparison_parsed'] is False
          and [x['name'] for x in result['output_attempts_snapshot']] == ['RUN_STARTED.json'] +
          [f'BOUND_{s}_{n}.json' for s, n in BATCHES] + ['ALL_NEW_BOUNDS_FROZEN.json', 'SAVED_TRUTH_AUDIT.json'])
    for row in result['output_attempts_snapshot']:
        check('durable-output/' + row['name'], row['complete'] and row['fsync_completed'] and row['close_completed']
              and row['written_bytes'] == row['expected']['bytes'])
    v3 = load('common_law/originals/V3_SOURCE_BUNDLE.original.json')
    previous = {x['filename']: x['content'].encode() for x in v3['files']}
    for name in ('source/paired_bounds.py', 'CONFIG.json', 'LOCAL_INVOCATION.json'):
        check('V3-before/' + name, read('v4_source/before/' + name) == previous[name])
    for name in ('source/saved_inputs.py', 'source/reanalyze.py'):
        check('V3-unchanged/' + name, read('v4_source/' + name) == previous[name])
    old_config = json.loads(previous['CONFIG.json'])
    check('config-only-pin-and-path', {k for k in config if config[k] != old_config[k]} == {'source_pins', 'output_path'})
    protocol = json.loads(data['PROTOCOL.json'])
    check('original-E0', protocol['menu']['comparisons'] == 144 and protocol['menu']['delta'] == '1/32'
          and protocol['menu']['seeds'] == [39001, 39002] and protocol['menu']['calibration_n'] == [64, 4096])
    shared = load('common_law/SHARED_LAW_RESULT.json')
    laws = {(x['state'], x['action']): x for x in json.loads(data['output/truth/LAW.json'])['rows']}
    graph_rows = []
    truth_rows = load('root_actual/SAVED_TRUTH_AUDIT.json')
    for seed, n in BATCHES:
        key = f'{seed}/{n}'
        batch = load(f'root_actual/BOUND_{seed}_{n}.json'); old = load(f'common_law/originals/V3/BOUND_{seed}_{n}.json')
        frame = json.loads(data[f'output/freezes/POLICY_{seed}_n{n}.json'])
        critic = {kind: {state: r(x['exact']) for state, x in rows.items()} for kind, rows in frame['critic_frames'].items()}
        check(key + '/bound-policy-probability-identity', batch['policies'] == old['policies'] ==
              {k: frame[k + '_policy'] for k in ('candidate', 'baseline')} and batch['probability_sets'] == old['probability_sets'])
        check(key + '/fixed-scope', batch['conditional_inconsistency'] is None and batch['new_event_or_true_law_counts_used'] is False
              and batch['new_actor_residual_transfer'] is False)
        for path, row in walk(batch):
            if path[0] == 'values':
                kind, state = path[1].split('/'); anchor = batch['values'][path[1]]['anchors'][path[3]]['anchor']
            else:
                state = path[1]; detail = batch['paired_differences'][state]['details'][path[3]]
                if path[-1] == 'propagation':
                    kind = anchor = None
                else:
                    kind = path[-1].split('_')[0]; anchor = detail['anchor']
            children = ['after.' + state[-1] + '.0', 'after.' + state[-1] + '.1']
            if kind is None:
                diffs = [p(batch['paired_differences'][s]['difference']) for s in children]
                ranges = [(min(p(batch['values']['candidate/' + s]['value'])[0], p(batch['values']['baseline/' + s]['value'])[0]),
                           max(p(batch['values']['candidate/' + s]['value'])[1], p(batch['values']['baseline/' + s]['value'])[1])) for s in children]
                action = batch['policies']['candidate'][state]
            else:
                values = [p(batch['values'][kind + '/' + s]['value']) for s in children]
                points = [critic[anchor][s] for s in children]
                diffs = [(v[0] - g, v[1] - g) for v, g in zip(values, points)]
                ranges = [(min(v[0], g), max(v[1], g)) for v, g in zip(values, points)]
                action = batch['policies'][kind][state]
            probability = p(batch['probability_sets'][state + '/' + action]['probability_interval'])
            propagation(row, at(old, path), diffs, ranges, probability, key + '/' + '/'.join(map(str, path)))
        truth = json.loads(data[f'output/truth/COMPARISON_{seed}_n{n}.json'])
        audit = next(x for x in truth_rows if (x['seed'], x['n']) == (seed, n))
        check(key + '/old-event', audit['original_event'] == truth['simultaneous_batch_mean_and_second_moment_event'])
        for state_key, row in batch['values'].items():
            check(key + '/two-anchors/' + state_key, len(row['anchors']) == 2 and {x['anchor'] for x in row['anchors']} == {'candidate', 'baseline'})
            parts = [(F(-1), F(0))]
            for a in row['anchors']:
                original, shift, local = p(a['original_Qg']), p(a['shift']), p(a['local'])
                check(key + '/local-sum/' + state_key + '/' + a['anchor'], local == (original[0] + shift[0], original[1] + shift[1]))
                parts.extend((local, p(a['C9'])))
            value, before = p(row['value']), p(old['values'][state_key]['value'])
            check(key + '/value-intersection/' + state_key, value == meet(*parts))
            check(key + '/value-contained-V3/' + state_key, inside(before, value))
            true_pair = p(audit['states'][state_key]['original_true_value'])
            check(key + '/saved-truth-contained/' + state_key, inside(value, true_pair))
            STATES.append({'batch': key, 'state': state_key, 'V4_in_V3': True})
        for state, row in batch['paired_differences'].items():
            check(key + '/difference-contained-V3/' + state, inside(p(old['paired_differences'][state]['difference']), p(row['difference'])))
        for state, row in batch['roots'].items():
            lo = r(row['combined_lower']); old_lo = r(old['roots'][state]['combined_lower'])
            check(key + '/root-max/' + state, lo == max(r(row[x]) for x in ('old_C10', 'local_lower', 'paired_lower')))
            check(key + '/root-flags/' + state, lo >= old_lo and row['strictly_positive'] == (lo > 0) and row['adopt'] is False)
            true_pair = p(truth['roots'][state]['true_candidate_minus_baseline'])
            check(key + '/true-lower/' + state, lo <= true_pair[0])
            ROOT_ROWS.append({'seed': seed, 'n': n, 'root': state, 'V3_lower': old['roots'][state]['combined_lower'],
                              'V4_lower': row['combined_lower'], 'display_only': display(lo), 'positive': lo > 0,
                              'truth_original': truth['roots'][state]['true_candidate_minus_baseline'], 'adopt': False})
        graph_rows.append(common_graph(frame, laws, key, shared))
    check('all-counts', len(PROPS) == 52 and len(SQUARES) == 20 and len(STATES) == 48 and len(ROOT_ROWS) == 8)
    check('strict-and-positive-counts', sum(x['strict'] for x in PROPS) == 10 and sum(x['positive'] for x in ROOT_ROWS) == 2)
    check('negative-truth-control', p(next(x for x in ROOT_ROWS if (x['seed'], x['n'], x['root']) == (39002, 64, 'root.0'))['truth_original'])[1] < 0)
    check('work-counts', result['work']['labels']['rectangle_sqrt_prepaid'] == 32 * len(SQUARES)
          and result['work']['labels']['signed_child_propagation'] == 52
          and sum(result['work']['labels'].values()) == result['work']['operations'] == 186435)
    best = max((x for x in ROOT_ROWS if x['root'] == 'root.1'), key=lambda x: r(x['V4_lower']))
    check('pooled-source', (best['seed'], best['n']) == (39002, 4096)
          and best['V4_lower'] == parents['root_actual']['root_review']['shared_law_V4_pooled_lower'])
    check('common-graphs', all(x['graphs'] == graph_rows[0]['graphs'] for x in graph_rows))
    return {'pooled_lower': best['V4_lower'], 'display_only': best['display_only'], 'from': [39002, 4096],
            'requires_all_four_batch_E0': True, 'standalone_n64_claim': False, 'graph_rows': graph_rows, 'adopt': False}


def common_graph(frame, laws, key, shared):
    stop = {'after.0.0': F(-3, 8), 'after.0.1': F(-1, 2), 'after.1.0': F(-1, 2),
            'after.1.1': F(-5, 8), 'root.0': F(-5, 8), 'root.1': F(-3, 4)}
    profile = {'h': '1', 'rho': '1', 'lambda': '1/4', 'beta': '1/4', 'M': '1'}

    def describe(policy, state):
        action = policy[state]
        if action == 'STOP':
            return {'state': state, 'kind': 'STOP', 'payoff': wire(stop[state]), 'stage_cost_charged': False}
        law = laws[state, action]
        if law['terminal']:
            check(key + '/joint-support/' + state + '/' + action, len(law['outcomes']) == len(law['joint_components']) == 8
                  and all(len(v) == 5 and sum(map(r, v), F()) == r(y) for v, y in zip(law['joint_components'], law['outcomes'])))
        else:
            check(key + '/ordered-children/' + state + '/' + action, law['outcomes'] == ['after.' + state[-1] + '.0', 'after.' + state[-1] + '.1'])
        rank = ('cheap', 'balanced', 'quality').index(action)
        fee = (F(1, 128), F(1, 64), F(1, 32))[rank] if law['terminal'] else (F(1, 64), F(1, 32), F(1, 16))[rank]
        if state == 'after.1.0':
            fee += F(23, 32)
        check(key + '/fee/' + state + '/' + action, r(law['cost']) == fee)
        return {'state': state, 'action': action, 'kind': 'continuation', 'profile': profile,
                'cost_rhs_once': law['cost'], 'common_law_symbol': state + '/' + action,
                'terminal': law['terminal'], 'joint_outcomes': law['outcomes'],
                'joint_components': law.get('joint_components'),
                'children': None if law['terminal'] else [describe(policy, s) for s in law['outcomes']]}

    graphs = {k: describe(frame[k + '_policy'], 'root.1') for k in ('candidate', 'baseline')}
    hashes = {k: hashlib.sha256((json.dumps(v, sort_keys=True, ensure_ascii=True, separators=(',', ':')) + '\n').encode()).hexdigest() for k, v in graphs.items()}
    prior = next(x for x in shared['pooled_transfer']['rows'] if (x['seed'], x['n']) == (frame['seed'], frame['n']))
    check(key + '/existing-full-common-law-proof', graphs == prior['graphs'] and hashes == prior['graph_sha256'])
    return {'seed': frame['seed'], 'n': frame['n'], 'graphs': graphs, 'sha256': hashes}


if __name__ == '__main__':
    error, summary = None, None
    try:
        summary = main()
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    result = {'schema': 'r349.v4.recovered-independent-saved-audit.v2', 'complete': error is None,
              'first_error': error, 'checks': CHECKS, 'propagations': PROPS, 'square_witnesses': SQUARES,
              'states': STATES, 'roots': ROOT_ROWS, 'summary': summary, 'input_pins': PINS,
              'new_candidate_import_sqrt_isqrt_NDU_root_model_solver_sample_test_H_ref_calls': 0,
              'scope': 'New saved-data audit ledger after executor replacement; original first stdout retained separately.'}
    with (ROOT / 'RECOVERY_AUDIT_RESULT.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write('\n')
    print(json.dumps({'complete': error is None, 'checks': len(CHECKS), 'propagations': len(PROPS),
                      'squares': len(SQUARES), 'roots': len(ROOT_ROWS), 'first_error': error}, sort_keys=True))
    raise SystemExit(0 if error is None else 1)
