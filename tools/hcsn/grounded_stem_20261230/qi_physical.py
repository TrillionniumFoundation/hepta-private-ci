"""Physical influence of single-row deletions. No answers, raw questions or new feedback."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compose_physical as c
from compose_physical import need, r, h, SOURCE
from compose_cell import compile_ops
import ap_hia as g
from fractions import Fraction

SUMMARY = 'e3e9db93b6ca254dc8ab160a00c5a00fb55b7ecc98079a2e1d443d79864561b0'
LEAVE = '44c3bf0d4a7831c0d33225e2a9397dd523291ead14c37ba0eb235ff58255fb95'
I = list(range(16))


def digest(v):
    return sha256(json.dumps(v, separators=(',', ':')).encode('ascii')).hexdigest()


def probe(m):
    a = h.m.dense_history(m.w, m.cfg, c.keys()[:, None])[:, 0]
    need(a.dtype == np.dtype('<f4') and a.shape == (8, 1024) and np.isfinite(a).all(), 'latent')
    return a


def bits(a, b):
    need(a.dtype == b.dtype == np.dtype('<f4') and a.shape == b.shape, 'F32')
    return int(np.count_nonzero(a.view('<u4') != b.view('<u4')))


def decode(m, y):
    u = c.keys().astype(float) @ m.w['input_projection.weight'][c.ROWS].astype(float).T
    z = (y[:, c.ROWS].astype(float)-u) / c.UNIT
    table = np.rint(z)
    need(np.max(abs(z-table)) < 0.25 and np.all((0 <= table) & (table <= 15)), 'decode')
    return table.astype(int).tolist()


def programs(trace):
    init = g.payload('init')
    cases = []
    for t in trace['items']:
        if t['obs'] is None:
            cases.append(None)
            continue
        o = t['obs']
        v = g._values([Fraction(a) for a in o['nums']], o['acts'])
        a, b = o['events']
        r0, s = min(7, 2+len(o['nums'])), 4*a+b
        fb = v[init[r0][s]]
        fallback = v[1] if fb is None else fb
        if any(o['locks']):
            v = [v[0]] * 16
        cases.append((r0, s, [fallback if x is None else x for x in v]))
    return cases


def answers(cases, w):
    return [None if x is None else x[2][w[x[0]][x[1]]] for x in cases]


def run(path, trial):
    proof = g._load('qi_exposure.json', SUMMARY)
    evidence = g._load('qi_leave.json', LEAVE)
    raw = trial.read_bytes()
    need(sha256(raw).hexdigest() == proof['prediction'] and not any(
        z['active'] for z in evidence['report']['target']), 'binding')
    need({t['after'] for t in evidence['edits']} == {t['table'] for t in proof['changes']}, 'deltas')
    cases = programs(json.loads(raw))
    base, act = r.bind(path)
    field, bounds = c.carve(base)
    need(bounds['hot'] > 11.9 and bounds['cold'] < -25.9 and bounds['old'] < -25.9 and
         bounds['minimum'] > .00035 and bounds['ratio'] < .1, 'layout')
    op, log = compile_ops()
    init = g.payload('init')
    first = [op(I, init[e]) for e in range(4)]
    maps = [op(first[s//4], init[s%4]) for s in I]

    def vm(w):
        need(w[:4] == init[:4], 'event rows')
        z = [t[:] for t in init]
        for i in range(4, 8):
            for j in I:
                result = op(maps[j], w[i])
                need(result == [w[i][j]]*16, 'HIA and flat lookup')
                z[i][j] = result[0]
        return answers(cases, z)

    target, _ = c.install(field, g.payload())
    duplicate, _ = c.install(field, g.payload())
    target_lat = probe(target)
    need(not bits(target_lat, probe(duplicate)), 'static repeat')
    need(digest(vm(decode(target, target_lat))) == proof['target'], 'target rule')
    del target, duplicate

    parent, _ = c.install(field, g.payload('joint'))
    before = probe(parent)
    w = decode(parent, before)
    need(w == g.payload('joint'), 'joint bank')
    old = vm(w)
    need(digest(old) == proof['joint'], 'joint rule')
    representative = max(proof['changes'], key=lambda t: t['changed'])
    control = None
    rows = []
    for e in proof['changes']:
        i, j, was, new = e['patch']
        child = c.patch(parent, i, j, was, new)
        after = probe(child)
        dst = decode(child, after)
        need(digest(dst) == e['table'], 'physical table')
        result = vm(dst)
        need(digest(result) == e['output'] and sum(a != b for a, b in zip(result, old)) ==
             e['changed'], 'output agreement')
        pos = (i, int(c.ROWS[j]))
        revert, transfer = after.copy(), before.copy()
        revert[pos] = before[pos]
        transfer[pos] = after[pos]
        need(decode(parent, revert) == w and decode(parent, transfer) == dst, 'one-coordinate mediation')
        need(answers(cases, decode(parent, revert)) == old and
             answers(cases, decode(parent, transfer)) == result, 'intervention')
        delta = (float(after[pos])-float(before[pos])) / c.UNIT
        spill = bits(before, revert)
        count = bits(before, after)
        need(count == 1+spill, 'intended activation')
        adj = bits(before @ base.heads.T, after @ base.heads.T)
        if e is representative:
            groups = c.domain(base)
            pin = c.digest(base, groups)
            need(c.digest(child, groups) == pin and child.actions() == act, 'protected representative')
            control = dict(table=e['table'], rows=sum(map(len, groups)), protected=pin,
                           actions=act['count'], child=child.digest())
        undo = c.patch(child, i, j, new, was)
        need(not bits(undo.w[c.KEY], parent.w[c.KEY]) and not bits(probe(undo), before), 'rollback')
        rows.append(dict(table=e['table'], changed=count, offsite=spill, projection=adj,
                         unit_delta=delta, calls=e['changed']))
    need(len(rows) == proof['all'] and log['good'] == 20+64*(len(rows)+2), 'coverage')
    need(base.digest() == r.PIN, 'base mutation')
    SOURCE.check()
    return dict(leave=LEAVE, comparison=SUMMARY, vm=log, representative=control, rows=rows,
                activations=int(before.size), variants=len(rows), independent_disagreements=0,
                changed_readouts=sum(t['calls'] > 0 for t in rows),
                max_offsite=max(t['offsite'] for t in rows),
                max_seven_projection=max(t['projection'] for t in rows),
                rollbacks=len(rows), devices=0)


if __name__ == '__main__':
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, separators=(',', ':')))
