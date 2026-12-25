"""Offline controlled intervention. Reads only immutable R13 files. No publication route."""
import os
for variable in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[variable] = '1'

from dataclasses import dataclass, replace
from pathlib import Path
import argparse
import hashlib
import json
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / 'protocol.json'
NOMINAL = 5
G = 15 / 16
DAY = 86400000
DIGEST = 'd48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
SEAL = '81f5589984d6c864d2459de5f1c76062c1481c5b79c18aadb5df8a43a0c8a295'


def check(b, reason='replay mismatch'):
    if not b:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


check(sha(PROTOCOL) == SEAL, 'changed design')
RULE = json.loads(PROTOCOL.read_text())
FEES = np.tile(RULE['fee_bp'], 3)
LAGS = np.repeat(np.arange(3), 4)
THRESHOLDS = np.array(RULE['offsets'])
GRID = np.arange(-64, 65) / 16
SIDES = np.array([1., -1.])


@dataclass
class Panel:
    time: np.ndarray
    idx: np.ndarray
    price: np.ndarray
    age: np.ndarray
    code: np.ndarray
    post: np.ndarray
    cost: np.ndarray
    pay: np.ndarray

    @property
    def dates(self):
        return self.time[::4] // DAY

    def sub(self, dates):
        keep = np.isin(self.dates, dates).repeat(4)
        live = keep[self.idx]
        return Panel(self.time[keep], keep.cumsum()[self.idx[live]]-1,
                     self.price[live], self.age[live], self.code[live],
                     self.post[live], self.cost[live], self.pay[keep])

    def mirror(self):
        pay = self.pay.copy()
        pay[..., 0] *= -1
        return replace(self, price=self.price[:, ::-1], code=self.code ^ 1, pay=pay)


def inputs(path):
    check(sha(path) == DIGEST, 'R13 binding')
    with np.load(path, allow_pickle=False) as data:
        source = {k: data[k] for k in ('M', 'V', 'alpha', 'beta')}
        p = {k: Panel(*(data[k+'_'+name] for name in ('t', 'ix', 'z', 'age', 'code', 'post', 'cost', 'pay')))
             for k in 'TAYWXZ'}
    for x in p.values():
        check((np.diff(x.time.reshape(-1, 4), axis=1) == 900000).all(), 'spacing')
        check((np.ptp(x.time.reshape(-1, 4)//DAY, axis=1) == 0).all(), 'day crossing')
        check(np.all((x.age >= 0) & (x.age <= 5000)) and np.all(np.diff(x.idx) > 0))
        check(np.all((x.code >= 0) & (x.code < 4)))
    dates = np.unique(p['Y'].dates)
    check(len(dates) == 9)
    t, a = p['T'], p['A'].sub(np.unique(p['A'].dates[p['A'].dates < dates[0]]))
    fit = Panel(np.r_[t.time, a.time], np.r_[t.idx, a.idx+len(t.time)],
                *(np.concatenate([getattr(t, k), getattr(a, k)]) for k in ('price','age','code','post','cost','pay')))
    groups = {'fit': fit, 'B': p['Y'].sub(dates[:3]), 'C': p['Y'].sub(dates[3:6]),
              'F': p['Y'].sub(dates[6:])}
    for k in 'AWXZ':
        groups[k+'_F'] = p[k].sub(dates[6:])
        if k != 'A':
            groups[k+'_all'] = p[k]
    for before, later in [('fit','B'), ('B','C')] + [('C', k) for k in ('F','W_F','X_F','Z_F','A_F')]:
        check(groups[before].time.max()+311000 < groups[later].time.min(), 'time embargo')
    return source, groups, p['Y']


def primitive(x):
    z = x.price.astype(float)
    l, r = z[:, :3], z[:, 6:3:-1]
    centre = ((l + r).sum(1) + z[:, 3]) / 7.
    cycle = x.time[x.idx] % DAY / DAY * (2*np.pi)
    slot = (x.idx % 4)*np.pi*.5
    e = np.c_[.5*(l+r)-centre[:, None], x.code//2, x.post[:, 0],
              np.log(x.post[:, 2].clip(1.e-12)), x.cost, np.log1p(x.age),
              np.cos(cycle), np.sin(cycle), np.cos(2*cycle), np.sin(2*cycle),
              np.cos(slot), np.sin(slot)]
    o = np.c_[.5*(r-l), 2*(x.code%2)-1.]
    return e, o


def scale(x):
    e, o = primitive(x)
    return e.mean(0), e.std(0).clip(.01), np.sqrt((o**2).mean(0)).clip(.01)


def design(x, norm, variant):
    e, o = primitive(x)
    e = ((e-norm[0])/norm[1]).clip(-4, 4)
    o = (o/norm[2]).clip(-4, 4)
    if variant == 'drop_price':
        e, o = e[:, 3:], o[:, 3:]
    if variant == 'drop_first':
        o = o[:, :3]
    if variant == 'drop_reset':
        e = np.delete(e, 3, axis=1)
    if variant == 'drop_belief':
        e = np.delete(e, (4, 5), axis=1)
    if variant == 'linear':
        return np.c_[np.ones(len(e)), e], o

    def sq(a):
        i, j = np.triu_indices(a.shape[1])
        return a[:, i]*a[:, j] / np.sqrt(18.)

    return (np.c_[np.ones(len(e)), e, sq(e), sq(o)],
            np.c_[o, (o[:, :, None]*e[:, None, :]).reshape(len(o), -1) / np.sqrt(18.)])


def outcome(x):
    # Allowed only for the old training slice or the signed-loss selector B.
    gross, ask_cost = x.pay[x.idx, 1].T
    y = np.nan_to_num((gross[:, None]*SIDES-ask_cost[:, None]-.1).clip(-4, 4), nan=-4.)
    return y


def target(y, grid):
    g = grid[None, None, :]
    v = y[:, :, None]
    up = np.minimum(v, g)-np.minimum(0, g)
    down = np.maximum(v, g)-np.maximum(0, g)
    both = np.concatenate([up, down], axis=2)
    return .5*(both[:, 0]+both[:, 1]), .5*(both[:, 0]-both[:, 1])


def fit_block(x, y, lam, method):
    n = len(x)
    a = (x.T@x)/n + lam*np.eye(x.shape[1])
    b = x.T@y/n
    if method == 'direct':
        weights = np.linalg.solve(a, b)
        steps = 1
    elif method == 'gd':
        # Full-batch gradient on the same objective via exact sufficient statistics.
        rate = 1. / np.linalg.eigvalsh(a)[-1]
        weights = np.zeros_like(b)
        for steps in range(1, 50001):
            grad = a@weights-b
            if np.max(abs(grad)) < 1.e-11:
                break
            weights -= rate*grad
        else:
            raise RuntimeError('gradient failed')
    else:
        raise ValueError(method)
    err = float(abs(a@weights-b).max())
    check(err < 1.e-9)
    return weights, {'steps': steps, 'gradient_inf': err}


@dataclass
class Model:
    norm: tuple
    variant: str
    lam: float
    grid: np.ndarray
    mean: np.ndarray
    side: np.ndarray

    def score(self, x):
        e, o = design(x, self.norm, self.variant)
        result = np.zeros((len(x.time), self.mean.shape[1], 2))
        result[x.idx, :, 0] = e@self.mean
        result[x.idx, :, 1] = o@self.side
        return result.reshape(len(x.dates), 4, -1, 2)


def fit(x, variant, lam, method='direct', shuffle=False, knots=GRID):
    normal = scale(x)
    e, o = design(x, normal, variant)
    y = outcome(x)
    if shuffle:
        y = np.random.default_rng(20261214).permutation(y)
    m, d = target(y, knots)
    mean, info_m = fit_block(e, m, lam, method)
    side, info_d = fit_block(o, d, lam, method)
    return Model(normal, variant, lam, knots, mean, side), {'common': info_m, 'direction': info_d}


def design_choice(fit_panel, design_panel):
    normal = scale(fit_panel)
    labels = outcome(fit_panel)
    gold = outcome(design_panel)
    reference = .5*(gold[:, 0]-gold[:, 1])
    scores = []
    for variant in RULE['encoding']:
        odd = design(fit_panel, normal, variant)[1]
        probe = design(design_panel, normal, variant)[1]
        for lam in RULE['penalty']:
            w, _ = fit_block(odd, .5*(labels[:, 0]-labels[:, 1]), lam, 'direct')
            risk = float(np.mean((probe@w-reference)**2))
            scores.append((risk, variant, lam))
    return min(scores), scores


def adjust(table, grid, credit, dt):
    # C(credit + gamma^dt * r) - C(credit), divided by gamma^dt.
    upper = credit >= 0
    b = np.where(upper, 4-credit, -4-credit) / G**dt
    b = b.clip(-4, 4)
    left = np.clip(np.searchsorted(grid, b, side='right')-1, 0, len(grid)-2)
    frac = (b-grid[left]) / (grid[left+1]-grid[left])
    left = left + np.where(upper, 0, len(grid))
    return table[left] + frac[..., None]*(table[left+1]-table[left])


def prepared(x, model, mode='full'):
    # Candidate histories indexed by *hypothetical prior slot and side*. Only
    # the observed prior settlement selected by the path may feed its next step.
    table = model.score(x)
    n = len(x.dates)
    action = np.zeros((n, 4), bool)
    action.ravel()[x.idx] = True
    gross = x.pay[:, LAGS, 0].reshape(n, 4, 12)
    paid = x.pay[:, LAGS, 1].reshape(n, 4, 12) + FEES
    pay = gross[:, :, None]*SIDES[None, None, :, None] - paid[:, :, None]
    score = np.full((n, 4, 4, 2, 12), -np.inf)
    direction = np.zeros(score.shape, np.int8)
    origin = np.full((n, 4), -np.inf)
    sign = np.zeros((n, 4), np.int8)

    def decide(z):
        d = z[..., 1]
        s = np.sign(d)
        if mode == 'flip':
            s = -s
        if mode == 'put':
            s = np.full_like(s, -1.)
        return np.where(s == 0, -np.inf, z[..., 0]+abs(d)), s

    for h in range(n):
        for j in range(4):
            if not action[h, j]:
                continue
            base = table[h, j, len(model.grid)-1]
            origin[h, j], sign[h, j] = decide(base)
            for i in range(j):
                if not action[h, i]:
                    continue
                old = pay[h, i]
                credit = np.nan_to_num(old) if mode != 'no_feedback' else np.zeros_like(old)
                z = adjust(table[h, j], model.grid, credit, j-i)
                val, s = decide(z)
                score[h, i, j] = np.where(np.isfinite(old), val, -np.inf)
                direction[h, i, j] = s
    return origin, sign, score, direction


def paths(x, prep, pairs, single=False):
    # First decision carries two rights. No evaluation payment is used here.
    origin, sign, score, direction = prep
    pairs = np.array(pairs)
    n, rows = len(x.dates), len(pairs)
    dates = np.arange(n)
    z = np.zeros((rows, n, 4, 12), np.int8)
    elig = origin[None, :, :] + pairs[:, None, 0, None] > 0
    slot = np.where(elig.any(2), elig.argmax(2), -1)
    for i in range(4):
        yes = slot == i
        z[:, :, i] = np.where(yes[:, :, None], sign[None, :, i, None], z[:, :, i])
        if single:
            continue
        remaining = np.broadcast_to(yes[:, :, None], (rows, n, 12)).copy()
        side = (sign[:, i] == -1).astype(int)
        for j in range(i+1, 4):
            now = (score[dates, i, j, side][None, :, :] + pairs[:, None, 1, None]) > 0
            take = remaining & now
            z[:, :, j] = np.where(take, direction[dates, i, j, side], z[:, :, j])
            remaining &= ~take
    check((abs(z).sum(2) <= 2).all())
    return z


def totals(x, acts):
    # Per policy x hour x condition x (known cash, lower, upper, unpriced).
    n = len(x.dates)
    pnl = np.where(acts, acts*x.pay[:, LAGS, 0].reshape(n, 4, 12)
                   - x.pay[:, LAGS, 1].reshape(n, 4, 12) - FEES, 0.)
    low = high = 0.
    for j in (3, 2, 1, 0):
        low = np.nan_to_num((pnl[:, :, j] + G*low).clip(-4, 4), nan=-4.)
        high = np.nan_to_num((pnl[:, :, j] + G*high).clip(-4, 4), nan=4.)
    return np.stack((np.nansum(pnl, axis=2), low, high, np.isnan(pnl).sum(2)), axis=-1)


def menu(x, model, mode='full'):
    offsets = THRESHOLDS
    if mode == 'single':
        pairs = np.c_[offsets, np.zeros(len(offsets))]
    elif mode == 'tied':
        pairs = np.c_[offsets, offsets]
    else:
        pairs = np.array([(v, u) for v in offsets for u in offsets])
    moves = paths(x, prepared(x, model, mode), pairs, mode == 'single')
    v = totals(x, moves).sum(1)
    valid = (v[:, :, 3] == 0).all(1) & (v[:, :, :2] > 1.e-10).all((1, 2))
    unique = len(np.unique(moves[valid].reshape(valid.sum().item(), moves.shape[1]*48), axis=0))
    if not valid.any():
        return None, {'passing': 0, 'unique': 0}
    best = min(np.flatnonzero(valid), key=lambda i: (-v[i, :, 1].min(), -v[i, :, 0].min(), pairs[i]@pairs[i], i))
    return tuple(pairs[best]), {'passing': int(valid.sum()), 'unique': unique}


def decide(x, model, selected, mode='full'):
    if selected is None:
        return np.zeros((len(x.dates), 4, 12), np.int8)
    return paths(x, prepared(x, model, mode), [selected], mode == 'single')[0]


def summarize(x, moves):
    raw = totals(x, moves[None])[0]
    total = raw.sum(0)
    daily = np.stack([raw[x.dates == day].sum(0) for day in np.unique(x.dates)])
    worst = np.maximum(np.sort(daily[:, :, :2], axis=0)[::-1], 0)
    tests, mins = [], []
    for k in (0, 1, 2):
        m = total[:, :2] - worst[:k].sum(0)
        tests.append(int(((m > 1.e-10).all(1) & (total[:, 3] == 0)).sum()))
        mins.append(m.min(0).tolist())
    nom = moves[:, :, NOMINAL]
    return {'call': int((nom == 1).sum()), 'put': int((nom == -1).sum()),
            'nominal': total[NOMINAL].tolist(), 'passes_del_012': tests,
            'minima_del_012': mins, 'max_holes': int(total[:, 3].max()),
            'second': int((abs(nom).sum(1) == 2).sum()),
            'path_variant_hours': int((moves != nom[:, :, None]).any((1, 2)).sum())}


def backprop(x, variant, seed):
    # Added nonlinear diagnostic. Hidden tanh has no bias in the odd stream.
    norm = scale(x)
    e, o = design(x, norm, variant)
    y = target(outcome(x), GRID)
    rng = np.random.default_rng(seed)
    layers = []
    for a, b in zip((e, o), y):
        width = 16
        w = rng.normal(size=(a.shape[1], width))/np.sqrt(a.shape[1])
        v = rng.normal(size=(width, b.shape[1]))/np.sqrt(width)
        first = [np.zeros_like(t) for t in (w, v)]
        second = [np.zeros_like(t) for t in (w, v)]
        for step in range(1, 513):
            h = np.tanh(a@w)
            residual = (h@v-b)/len(a)
            grad = [a.T@((residual@v.T)*(1-h*h))+.01*w, h.T@residual+.01*v]
            for i, param in enumerate((w, v)):
                first[i] = .9*first[i] + .1*grad[i]
                second[i] = .999*second[i] + .001*grad[i]**2
                param -= .01*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1.e-8)
        layers.append((w, v))
    return Neural(norm, variant, .01, GRID, *layers)


class Neural(Model):
    def score(self, x):
        result = np.zeros((len(x.time), len(self.grid)*2, 2))
        for j, (a, weights) in enumerate(zip(design(x, self.norm, self.variant), (self.mean, self.side))):
            result[x.idx, :, j] = np.tanh(a@weights[0])@weights[1]
        return result.reshape(len(x.dates), 4, -1, 2)


def old(x, source):
    z = x.price.astype(float)
    z = np.exp(z-z.max(1, keepdims=True))
    p = source['beta'] + source['alpha'] * z / z.sum(1, keepdims=True)
    v = G*source['V'][x.idx % 4]
    score = np.zeros((len(x.time), 2), dtype='i1')
    u = np.stack([((s*source['M']-x.cost[:, None, None]-.1+v[:, :2, None]).clip(-4, 4)
                   * p[:, None, :]).sum(2)-v[:, 1:] for s in SIDES], 2)
    score[x.idx] = np.where(u.max(2)+np.array([0., -.0730286]) > 0, 1-2*u.argmax(2), 0)
    left = np.full(len(x.dates), 2)
    actions = np.zeros((len(left), 4), dtype='i1')
    for j in range(4):
        actions[:, j] = np.where(left > 0, score[j::4][np.arange(len(left)), left-1], 0)
        left -= abs(actions[:, j])
    return np.repeat(actions[:, :, None], 12, axis=2)


def mean_error(x, model):
    z = model.score(x).reshape(len(x.time), -1, 2)[x.idx, len(model.grid)-1]
    y = outcome(x)
    d = .5*(y[:, 0]-y[:, 1])
    return dict(signed_mse=float(np.mean((z[:, 1]-d)**2)), flipped_mse=float(np.mean((z[:, 1]+d)**2)),
                zero_mse=float(np.mean(d*d)), mean_mse=float(np.mean((z[:, 0]-y.mean(1))**2)))


def walk(y, model, mode):
    dates = np.unique(y.dates)
    moves, records = [], []
    for i in range(3, 9):
        calibration = y.sub(dates[i-3:i])
        today = y.sub([dates[i]])
        check(calibration.time.max()+311000 < today.time.min(), 'walk embargo')
        pair, _ = menu(calibration, model, mode)
        moves.append(decide(today, model, pair, mode))
        records.append({'date': str(np.datetime64(int(dates[i]), 'D')), 'offsets': pair})
    return dict(decisions=records, combined=summarize(y.sub(dates[3:]), np.vstack(moves)),
                early=summarize(y.sub(dates[3:6]), np.vstack(moves[:3])),
                late=summarize(y.sub(dates[6:]), np.vstack(moves[3:])))


def run(path):
    src, p, y = inputs(path)
    best, choices = design_choice(p['fit'], p['B'])
    _, variant, lam = best
    model, direct = fit(p['fit'], variant, lam)
    gd, info = fit(p['fit'], variant, lam, 'gd')
    test = ['C','F','W_F','X_F','Z_F','A_F','W_all','X_all','Z_all']
    out = dict(source=DIGEST, design=SEAL, rows={k:len(x.idx) for k,x in p.items()},
               candidates=choices, selected=best, normal=direct, gd=info,
               max_weight_gap=float(max(abs(gd.mean-model.mean).max(), abs(gd.side-model.side).max())),
               shape=[list(t.shape) for t in (model.mean, model.side)],
               errors={k:mean_error(x, model) for k, x in p.items()},
               baselines={'prior_offset': {k:summarize(p[k], old(p[k], src)) for k in test}},
               rolling={m:walk(y, model, m) for m in ('full','flip','put')})
    arms = {mode: (model, mode) for mode in ('full','flip','put','single','no_feedback','tied')}
    arms['gd'] = gd, 'full'
    arms['gd_flip'] = gd, 'flip'
    arms['permuted'] = fit(p['fit'], variant, lam, shuffle=True)[0], 'full'
    arms['permuted_flip'] = arms['permuted'][0], 'flip'
    flipped = replace(model, side=-model.side)
    arms['flipped_no_feedback'] = flipped, 'no_feedback'
    arms['flipped_single'] = flipped, 'single'
    arms['flipped_tied'] = flipped, 'tied'
    arms['zero_odd'] = replace(model, side=np.zeros_like(model.side)), 'full'
    for name in RULE['encoding']:
        val = fit(p['fit'], name, lam)[0]
        arms['encoding_'+name] = val, 'full'
        arms['flipped_'+name] = val, 'flip'
    for seed in (7, 23, 41):
        val = backprop(p['fit'], variant, seed)
        arms['mlp_'+str(seed)] = val, 'full'
        arms['mlp_flip_'+str(seed)] = val, 'flip'
    focus, _ = menu(p['C'], model, 'flip')
    out['arms'] = {}
    for name, (net, mode) in arms.items():
        choice, counts = menu(p['C'], net, mode)
        out['arms'][name] = dict(selection=choice, counts=counts,
            panels={k:summarize(p[k], decide(p[k], net, choice, mode)) for k in test},
            same_offsets={k:summarize(p[k], decide(p[k], net, focus, mode)) for k in ('C','F')},
            ungated={k:summarize(p[k], decide(p[k], net, (0.,0.), mode)) for k in ('C','F')},
            error=mean_error(p['F'], net))
    pairs = [(0.,0.), focus]
    check(focus is not None)
    for k in test:
        for pair in pairs:
            for mode in ('full','flip'):
                ref = decide(p[k], model, pair, mode)
                check(np.array_equal(decide(p[k], gd, pair, mode), ref), 'GD')
                check(np.array_equal(decide(p[k].mirror(), model, pair, mode), -ref), 'reflection')
                if mode == 'flip':
                    check(np.array_equal(decide(p[k], flipped, pair), ref), 'weight sign')
    out['agreement'] = {'GD_and_mirror_actions': int(sum(len(p[k].time) for k in test)*12*4),
                        'matrix_negation_actions': int(sum(len(p[k].time) for k in test)*12*2)}
    check(sha(path) == DIGEST)
    return out


def compact(out):
    # The full nested structure is also available via run() for independent reviews.
    out['columns'] = ['Call', 'Put', 'nominal priced cash', 'nominal utility lower',
                      'max unpriced', 'passes delete 0', 'passes delete 1',
                      'passes delete 2', 'hours using two rights', 'hours varying by scenario']
    out['focus'] = out['arms']['flip']['panels']
    out['arms']['flip']['panels'] = out['focus'].copy()
    for arm in out['arms'].values():
        for key in ['panels', 'same_offsets', 'ungated']:
            for k, row in arm[key].items():
                arm[key][k] = [row['call'], row['put'], *row['nominal'][:2], row['max_holes'],
                               *row['passes_del_012'], row['second'], row['path_variant_hours']]
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    print(json.dumps(compact(run(parser.parse_args().archive)), allow_nan=False, indent=1))
