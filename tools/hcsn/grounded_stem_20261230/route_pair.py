"""Confirm the matched initial-drift and reset field with segment-sign enumeration."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack

from route_shift import (HERE, SOURCE, DEC, UNIT, contains, loss, model, mul,
                         number, require, sub)
from route_feedback import ONE, V, law, check_pair


def verify_proof(record, base):
    params, target = base['parameters'], base['target']
    C, I = map(number, target)

    def at(a, alpha):
        return law(params, a, alpha=alpha)['value']

    small, large = at(1.25, 0.)[0], at(.5, 1.)[0]
    contains(record['minimum'], small, 'at zero')
    contains(record['maximum'], large, 'at one')
    require(record['corners'] and small[0] > C[1] and large[1] < C[0], 'inner range')
    require([e['a'] for e in record['endpoints']] == [.5, 1.25], 'endpoints')
    for i, line in enumerate(record['endpoints']):
        a = line['a']
        require(0 < line['left'] < line['right'] < 1, 'inner bracket')
        L, R = at(a, line['left']), at(a, line['right'])
        check_pair(line['L'], L, 'left')
        check_pair(line['R'], R, 'right')
        require(line['ok'] and L[0][0] > C[1] and R[0][1] < C[0], 'inner proof')
        require((i == 0 and R[1][0] > I[1]) or (i == 1 and L[1][1] < I[0]), 'outer')
    require(record['exists'], 'exists')
    r = law(params, record['a'], alpha=record['alpha'])
    drift = mul(V, sub(mul(number(2), r['wx']), ONE))
    contains(record['drift'], drift, 'inferred drift')
    d0 = (drift[0]+drift[1])/(2*UNIT)
    require(d0 == record['d0'], 'rounding')
    expected = pack('<4d', record['a'], d0, -8., params[2]).hex()
    require(record['field'] == expected, 'identity')
    return expected


def check_row(row, source, window, offset=0.):
    x, a, d, sn, h, T = source['parameters']
    target = source['target']
    before = model(*map(number, (x+offset, a, d, sn, h, T)))
    trial = window.predict(x+offset, d)
    require(source['input'] == row['input'] and trial['mu'] == row['mu'], 'input')
    if trial['alpha'] is not None:
        contains(row['alpha'], trial['alpha'], 'matched alpha')
    quantities = trial['value']
    check_pair(row['value'], quantities, 'readout')
    old, new = loss(before, target), loss(quantities, target)
    contains(row['loss'], new, 'loss')
    contains(row['old'], old, 'old')
    require(row['improved'] == (new[1] < old[0]), 'control')
    errors = [max(map(abs, sub(v, number(t)))) for v, t in zip(quantities, target)]
    require(all(z*DEC <= int(y)*UNIT for z, y in zip(errors, row['residuals'])), 'error bounds')
    require(row['point'] == (max(errors)*10**10 <= UNIT), 'point')
    if offset:
        require((number(target[0])[0]-quantities[0][1])*10**10 > UNIT and
                errors[1]*10**10 <= UNIT, 'perturbation')
    return new


def verify(doc, archive, previous, source):
    from route_pair_field import FEEDBACK_EDIT, PRIOR_EDIT, Window
    require(doc['schema'] == 'hepta.hcsn.feedback-pair.v1' and
            doc['protocol'] == '9c2f187d36ed28979353fd0e41aca617c156aaa9'
            and doc['source'] == SOURCE and int(doc['scale']) == DEC, 'protocol')
    cases = archive['inputs']
    require(len(cases) == 5, 'contexts')
    raw = [source['baseline_before']]+source['controls_before']
    targets = [source['point_target']]+source['control_targets']
    for row, old, target in zip(cases, raw, targets):
        require(row['parameters'] == old['contexts'][1]['parameters'] and
                row['input'] == old['input'] and row['target'] == target, 'binding')
    payload = verify_proof(doc['result'], cases[0])
    require(payload == FEEDBACK_EDIT.hex() and PRIOR_EDIT.hex() == archive['methods'][0]['f64le'],
            'fields')
    require(len(doc['cross']) == 4 and [z['diff'] for z in doc['neighbors']] == [-2, -1, 1, 2],
            'panels')
    trials = [(w, k) for w in (PRIOR_EDIT, FEEDBACK_EDIT) for k in ('constant', 'feedback')]
    bits, = unpack('<Q', FEEDBACK_EDIT[8:16])
    for diff in (-2, -1, 1, 2):
        trials.append((FEEDBACK_EDIT[:8]+pack('<Q', bits+diff)+FEEDBACK_EDIT[16:], 'feedback'))
    panels, losses = doc['cross']+doc['neighbors'], []
    for idx, (record, (weights, kind)) in enumerate(zip(panels, trials)):
        window = Window(weights, kind)
        require(record['kind'] == kind and record['bytes'] == weights.hex() and
                len(record['rows']) == 5, 'layout')
        risks = []
        for i, line in enumerate(record['rows']):
            risks.append(check_row(line, cases[i], window))
            if idx < 2:
                v = previous['comparison'][1]['rows'][i][kind]
                require(v['value'] == line['value'] and v['loss'] == line['loss'], 'prior')
        controls = sum(r['improved'] for r in record['rows'][1:])
        require(controls == record['controls'] and
                (record['rows'][0]['point'] and controls == 4) == record['pass'], 'accept')
        losses.append(risks)
    wins = [a[1] < b[0] for a, b in zip(losses[3][1:], losses[0][1:])]
    require(wins == doc['wins'] and doc['prior_reproduced'] and
            doc['pass'] == panels[3]['pass'], 'dominance')
    check_row(doc['shifted'], cases[0], Window(), 2.**-27)
    original = Window(PRIOR_EDIT, 'constant')
    restored = Window(original.field, original.kind)
    require(all(original.predict(x, d) == restored.predict(x, d)
                for x, _, d, *_ in (r['parameters'] for r in cases)), 'rollback')
    return dict(verified=True, windows=41, primary=doc['pass'], old_edit_controls=sum(wins),
                neighbors_passing=sum(r['pass'] for r in panels[4:]), rollback_equal=True,
                shifted_count=False, shifted_rate=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_pair.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    args = parser.parse_args()

    def pinned(path, digest):
        data = path.read_bytes()
        require(sha256(data).hexdigest() == digest, 'source digest')
        return json.loads(data)

    old = pinned(HERE/'route_shift.json',
                 '48f5f745307d1a72aa17c090e4ac7c7c8c35b058ed67b905a02e71a1988a6bdf')
    prev = pinned(HERE/'route_feedback.json',
                  '59478e6a968121b399cb596c941e8d6b9096f60b4c482ad6d975608eaf4ab401')
    print(json.dumps(verify(json.loads(args.check.read_text(encoding='utf-8-sig')),
                            old, prev, pinned(args.source, SOURCE))))
