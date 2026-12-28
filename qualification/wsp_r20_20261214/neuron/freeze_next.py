"""Frozen R20 control heads, forward-only. Inputs are R13 and clock dictionaries.

replay(r13, panels) returns aggregate observations. Local diagnostic actions are
available via replay(r13, panels, return_actions=True) as a separate return value.
No current PRICE features and no future target are required for action selection.
"""
from pathlib import Path
import sys
import argparse
import json
import hashlib
import os
for variable in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[variable] = '1'

HERE = Path(__file__).resolve().parent
if hashlib.sha256((HERE/'joint_credit.py').read_bytes()).hexdigest() != '18dd524a8f2e96b1bfa331031f008f1b5c70b1f99b835f5605bc02ee3cd6865f':
    raise RuntimeError('wrong control source')
if __package__:
    from . import joint_credit as jc
else:
    sys.path.insert(0, str(HERE))
    import joint_credit as jc
import numpy as np

# Selected on Dec 4, 7, 8 UTC. Do not tune these constants on a new panel.
TRANSFER = (0.007547083090964201, 3.3708431729352704e-05)
GRID_FLIP = (0., .0625)
ARMS = {
    'transfer': (TRANSFER, -1, True),
    'grid_flip': (GRID_FLIP, -1, True),
    'pooled': ((0.0007843512783436376, 0.010317028764739049), -1, True),
    'wait': (None, 1, True),
    'primary': (None, 1, True),     # Original signed fit failed C and abstains.
    'unflipped': (TRANSFER, 1, True),
    'no_credit': (TRANSFER, -1, False),
    'put_only': (TRANSFER, 0, True),
}
FIELDS = ('t', 'ix', 'cost', 'code', 'age', 'post', 'pay')


def source(r13):
    path = Path(r13)
    if path.is_dir():
        path = path/'control'/'sample.npz'
    _, p, _ = jc.inputs(path)
    # Only the prescribed fit slice supplies training features and labels.
    return jc.fit(p['fit'], 'drop_price', 16)[0]


def unpack(raw):
    t, ix, cost, code, age, post, pay = [np.asarray(raw[k]) for k in FIELDS]
    t = t.reshape(-1)
    jc.check(len(t) > 0 and len(t)%4 == 0 and np.issubdtype(t.dtype, np.integer), 'slot UTC milliseconds')
    jc.check((np.diff(t.reshape(-1, 4), axis=1) == 900000).all() and (np.diff(t) > 0).all(), 'slot spacing')
    jc.check((np.ptp(t.reshape(-1, 4)//jc.DAY, axis=1) == 0).all(), 'date crossing')
    n = len(ix)
    jc.check(ix.shape == cost.shape == code.shape == age.shape == (n,), 'observed alignment')
    jc.check(np.all(ix == ix.astype(int)) and np.all((ix >= 0) & (ix < len(t))) and
             np.all(np.diff(ix) > 0), 'slot address')
    jc.check(np.isfinite(cost).all() and (cost >= 0).all() and ((age >= 0) & (age <= 5000)).all(), 'cost/age')
    jc.check(np.all(code == code.astype(int)) and np.all((code >= 0) & (code < 4)), 'history bits')
    if n == 0:
        post = post.reshape(0, 3)
    jc.check(post.ndim == 2 and post.shape[0] == n and post.shape[1] >= 3 and
             np.isfinite(post).all(), 'posterior')
    pay = pay.astype(float)
    if pay.shape == (len(t)//4,4,3,2):
        pay = pay.reshape(len(t),3,2)
    jc.check(pay.shape == (len(t), 3, 2) and not np.isinf(pay).any(), 'settlement geometry')
    jc.check(np.all(np.isnan(pay[:, :, 1]) | (pay[:, :, 1] >= 0)), 'settlement cost')
    # Frozen drop_price encoder uses no PRICE coordinates. A zero-width array
    # preserves the generic scoring structure without generating proxy logits.
    return jc.Panel(t, ix.astype(int), np.empty((n, 0)), age, code.astype(int), post, cost, pay)


def evaluate_features(x, model):
    # Exactly the retained columns of the historical encoder. No input for PRICE.
    a = x.time[x.idx] % jc.DAY / jc.DAY * (2*np.pi)
    slot = (x.idx%4)*np.pi*.5
    e = np.c_[x.code//2, x.post[:, 0], np.log(x.post[:, 2].clip(1.e-12)), x.cost, np.log1p(x.age),
              np.cos(a), np.sin(a), np.cos(2*a), np.sin(2*a), np.cos(slot), np.sin(slot)]
    mu, sd, rms = model.norm
    e = ((e-mu[3:])/sd[3:]).clip(-4,4)
    o = ((2*(x.code%2)-1.)/rms[-1]).clip(-4,4)[:, None]
    i, j = np.triu_indices(11)
    even = np.c_[np.ones(len(e)), e, e[:,i]*e[:,j]/np.sqrt(18.), o*o/np.sqrt(18.)]
    odd = np.c_[o, o*e/np.sqrt(18.)]
    table = np.zeros((len(x.time), 258, 2))
    table[x.idx, :, 0] = even@model.mean
    table[x.idx, :, 1] = odd@model.side
    return table


def forward(x, table, arm):
    pair, orientation, feedback = ARMS[arm]
    moves = np.zeros((len(x.dates),4,12), np.int8)
    if pair is None:
        return moves
    live = np.zeros(len(x.time), bool)
    live[x.idx] = True
    for h in range(len(x.dates)):
        for z, (lag, fee) in enumerate(zip(jc.LAGS, jc.FEES)):
            previous = None
            for j in range(4):
                k = 4*h+j
                if not live[k]:
                    continue
                if previous is None:
                    val = table[k, 128]
                    bias = pair[0]
                else:
                    i, paid = previous
                    jc.check(x.time[i]+311000 < x.time[k], 'immature settlement')
                    if not np.isfinite(paid):
                        break
                    b = paid if feedback else 0.
                    knot = ((4 if b >= 0. else -4)-b)/jc.G**(k-i)
                    block = table[k,:129] if b >= 0 else table[k,129:]
                    val = np.array([np.interp(knot,jc.GRID,series) for series in block.T])
                    bias = pair[1]
                if val[0]+abs(val[1])+bias <= 0 or (orientation and val[1] == 0):
                    continue
                sign = int(np.sign(val[1]))*orientation if orientation else -1
                moves[h,j,z] = sign
                if previous is not None:
                    break
                # Current settlement can first influence a later slot.
                gross, cost = x.pay[k,lag]
                previous = (k, sign*gross-cost-fee)
    return moves


def replay(r13, panels, return_actions=False):
    model = source(r13)
    reports, actions = {}, {}
    for name, raw in panels.items():
        jc.check(name in ('Y','W','X','Z','A'), 'clock identifier')
        x = unpack(raw)
        table = evaluate_features(x, model)
        report = {'slots':len(x.time), 'inputs':len(x.idx), 'days':len(np.unique(x.dates)),
                  'arms':{}}
        actions[name] = {}
        for arm in ARMS:
            act = forward(x, table, arm)
            actions[name][arm] = act
            summary = jc.summarize(x, act)
            summary['stress'] = jc.totals(x,act[None])[0].sum(0).tolist()
            # No claim of stability if too few dates exist.
            for depth in (1,2):
                if report['days'] <= depth:
                    summary['passes_del_012'][depth] = None
                    summary['minima_del_012'][depth] = None
            report['arms'][arm] = summary
        reports[name] = report
    return (reports, actions) if return_actions else reports


def old_test(r13):
    path = Path(r13)
    if path.is_dir():
        path = path/'control'/'sample.npz'
    _, p, _ = jc.inputs(path)
    history = {k: p['F' if k == 'Y' else k+'_F'] for k in 'YWXZA'}
    panels = {k: dict(zip(FIELDS,(x.time,x.idx,x.cost,x.code,x.age,x.post,x.pay))) for k,x in history.items()}
    out, moves = replay(path, panels, True)
    model = source(path)
    matches = 0
    for k, x in history.items():
        np.testing.assert_allclose(evaluate_features(unpack(panels[k]), model),
                                   model.score(x).reshape(len(x.time),258,2), rtol=0., atol=1.e-12)
        for arm, (pair, flag, feedback) in ARMS.items():
            branch = model if flag >= 0 else jc.replace(model, side=-model.side)
            mode = 'put' if flag == 0 else ('full' if feedback else 'no_feedback')
            ref = jc.decide(x, branch, pair, mode)
            jc.check(np.array_equal(ref, moves[k][arm]), 'frozen clock mismatch')
            matches += int(ref.size)
    return {'matched_scenario_slots':matches, 'arms':list(ARMS),
            'historical_transfer_passes':{k:t['arms']['transfer']['passes_del_012'] for k,t in out.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('r13', type=Path)
    parser.add_argument('archive', nargs='?', type=Path, help='NPZ keys Y_t,Y_ix,... no pickles')
    args = parser.parse_args()
    if args.archive is None:
        result = old_test(args.r13)
    else:
        with np.load(args.archive, allow_pickle=False) as db:
            clocks = {k:{f:db[k+'_'+f] for f in FIELDS} for k in 'YWXZA' if k+'_t' in db}
        jc.check(bool(clocks), 'no clock')
        result = replay(args.r13, clocks)
    print(json.dumps(result, indent=2, allow_nan=False))
