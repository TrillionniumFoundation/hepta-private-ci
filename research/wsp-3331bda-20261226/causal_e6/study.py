"""Causal tests on archived E6. All interventions operate in memory only."""
from __future__ import annotations

import copy
import gzip
import itertools
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'neuron_evidence'))
import guard as g
from guard import BASE, CTX, MODEL, TERMINAL, F, children, context, np, worlds, ex

assert sha256((HERE / 'PROTOCOL.md').read_bytes()).hexdigest() == (
    '49fba1a483cf599bec301241e13f705e23e1383c28c8bf6a311429d72d079128')
assert sha256(Path(g.__file__).read_bytes()).hexdigest() == (
    'f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2')
W, V, B, D = (BASE.network[k] for k in ('w1', 'w2', 'b1', 'b2'))
assert W.shape == (48, 85) and V.shape == (4, 48) and not W[:, 3].any()
SEEDS = dict(calibration=451928171, heldout=451928519, random=451928763, bootstrap=451929031)
ARMS_OBS = ('empty', 'opposite', 'top12', 'omit12', 'random12', 'belief', 'q', 'swap')
ARMS_PHYS = tuple(k + '_' + stage for k in ('absorb', 'reset') for stage in
                  ('past', 'future', 'both', 'belief', 'q'))
ARMS_FEE = ('direct', 'adam', 'forward', 'clamp', 'reverse')
ARMS_END = ('stop', 'bank', 'bank_stop')
ARMS = ('e6',) + ARMS_OBS + ('raw',) + ARMS_PHYS + ARMS_FEE + ARMS_END
ANCHOR, PRICE = .05, 14
COLS = ('WAIT', 'READ', 'REPAIR', 'logit')
SCORES = ('mean', 'pooled_CVaR95', 'calls', 'J', 'F_eta')


def digest(x):
    return sha256(context.canonical(x).encode()).hexdigest()


def encoded(p, s, actor=BASE):
    mass, bank, pub = actor.represent(p, s)
    return np.r_[pub, mass, bank]


def evaluate(x, actor=BASE):
    n = actor.network
    h = np.tanh(n['w1'] @ x + n['b1'])
    return h, n['w2'] @ h + n['b2']


def scores(z):
    p = float(BASE.sigmoid(z[3]))
    return np.array([0., *z[:3], 1 - 2*p, 2*p - 1])


def choose(mask, q):
    return int(np.argmax(np.where(mask, q, -np.inf)))


def successful(p):
    s, action = CTX.initial(p), 2
    while True:
        c = children(p, s, action)
        if len(c) == 3:
            assert c[1]['tick'] == p['read_delay'][0]
            assert CTX.legal(p, c[1]) == CTX.legal(p, c[2])
            return c[1:]
        s, action = c[0], 1


def matched(p):
    pair = successful(p)
    a, b = (encoded(p, s) for s in pair)
    assert np.flatnonzero(a[:43] != b[:43]).tolist() == [7]
    assert all(np.array_equal(scores(evaluate(x)[1]), BASE.predict(p, s)['q'])
               for x, s in zip((a, b), pair))
    return a, b, CTX.legal(p, pair[0])


def ranked(training):
    dh = [abs(evaluate(b)[0] - evaluate(a)[0]) for p in training for a, b, _ in [matched(p)]]
    weights = np.mean(dh, axis=0) * np.linalg.norm(V, axis=0)
    rank = np.argsort(-weights, kind='stable')
    rng = np.random.default_rng(SEEDS['random'])
    random = {k: [rng.choice(48, k, replace=False) for _ in range(128)] for k in (4, 12, 24)}
    return rank, weights, random


def actions(mask, z):
    v = 2 * BASE.sigmoid(z[..., 3]) - 1
    q = np.stack([np.zeros_like(v), *np.moveaxis(z[..., :3], -1, 0), -v, v], axis=-1)
    return np.argmax(np.where(mask, q, -np.inf), axis=-1)


def minimal_sign(h, z, donor, target):
    """Minimum hidden copies needed to strictly cross the zero-logit boundary."""
    if z[3] * target[3] >= 0:
        return None
    aligned = (donor - h) * V[3] * np.sign(target[3])
    sorted_idx = np.argsort(-aligned)
    k = 1 + int(np.argmax(aligned[sorted_idx].cumsum() > abs(z[3])))
    verify = h.copy()
    verify[sorted_idx[:k]] = donor[sorted_idx[:k]]
    assert (V @ verify + D)[3] * target[3] > 0
    assert aligned[sorted_idx[:k-1]].sum() <= abs(z[3]) + 1e-12
    indispensable = int(np.sum(aligned >= abs(target[3])))
    return k, indispensable


def observe(test, rank, random):
    # Paired actions in both directions, including action-stable controls.
    pairs = [matched(p) for p in test]
    masks = np.repeat([q for a, b, q in pairs], 2, axis=0)
    x0 = np.array([x for a, b, _ in pairs for x in (a, b)])
    x1 = np.array([x for a, b, _ in pairs for x in (b, a)])
    h, z = (np.array(v) for v in zip(*(evaluate(x) for x in x0)))
    u, y = (np.array(v) for v in zip(*(evaluate(x) for x in x1)))
    dh = u - h
    error = abs(y - z - dh @ V.T).max()
    assert error < 1e-12
    a0, a1 = actions(masks, z), actions(masks, y)
    flip = a0 != a1
    result = dict(pairs=len(test), oriented_changed=int(flip.sum()), oriented_same=int((~flip).sum()),
                  max_additivity_error=float(error), transitions_0_to_1=np.bincount(
                      6*a0[::2] + a1[::2], minlength=36).reshape(6, 6).tolist())
    def measure(out):
        a = actions(masks, out)
        return dict(hit=int(np.sum((a == a1) & flip)), stayed=int(np.sum((a == a0) & flip)),
                    other=int(np.sum((a != a1) & (a != a0) & flip)),
                    false_change=int(np.sum((a != a0) & ~flip)),
                    residual_rms=float(np.sqrt(np.mean((out-y)**2))))

    result['patch'] = patches = dict(
        empty=measure(z), all=measure(y), belief=measure(np.c_[z[:, :3], y[:, 3]]),
        q=measure(np.c_[y[:, :3], z[:, 3]]))
    # Match actual permutation of tied terminal columns exactly.
    swap = z * np.array([1, 1, 1, -1])
    assert all(choose(m, scores(zz)[[0, 1, 2, 3, 5, 4]]) == i
               for m, zz, i in zip(masks, z, actions(masks, swap)))
    patches['swap'] = measure(swap)

    # Shapley allocations over the three non-overlapping groups, before sigmoid.
    groups = (slice(7, 8), slice(43, 76), slice(76, 85))
    names = ('symbol', 'mass', 'bank')
    outputs = {0: z, 7: y}
    for key in range(1, 7):
        x = x0.copy()
        pieces = []
        for j, cols in enumerate(groups):
            if key & (1 << j):
                x[:, cols] = x1[:, cols]
                pieces.append(names[j])
        outputs[key] = np.array([evaluate(t)[1] for t in x])
        patches['+'.join(pieces)] = measure(outputs[key])
    contributions = np.zeros((3, *z.shape))
    for order in itertools.permutations(range(3)):
        key = 0
        for j in order:
            after = key | (1 << j)
            contributions[j] += (outputs[after]-outputs[key])/6
            key = after
    error = np.max(abs(contributions.sum(0) - (y - z)))
    assert error < 1e-12
    result['shapley'] = dict(outputs=COLS, max_error=float(error),
        full_mean_0_to_1=np.mean((y-z)[::2], axis=0).tolist(),
        signed_mean_0_to_1={k: v.tolist() for k, v in zip(names, contributions[:, ::2].mean(1))},
        mean_absolute={k: v.tolist() for k, v in zip(names, abs(contributions).mean(1))})
    mins = [c for args in zip(h, z, u, y) if (c := minimal_sign(*args)) is not None]
    result['sign'] = dict(changes=len(mins), exact_min_counts=np.bincount(
        [k for k, n in mins]).tolist(), individually_indispensable_counts=np.bincount(
        [n for k, n in mins]).tolist())
    result['random'] = {}
    for k in (4, 12, 24):
        def copied(ids):
            moved = h.copy()
            moved[:, ids] = u[:, ids]
            return measure(np.array([V @ v + D for v in moved]))
        patches[f'top{k}'] = copied(rank[:k])
        patches[f'omit{k}'] = copied(rank[k:])
        controls = [copied(ids) for ids in random[k]]
        result['random'][k] = dict(
            n=len(controls), quantiles=[.025, .5, .975], first=controls[0],
            at_least_ranked=sum(t['hit'] >= patches[f'top{k}']['hit'] for t in controls),
            distribution={key: np.quantile([t[key] for t in controls], [.025, .5, .975]).tolist()
                          for key in controls[0]})
    return result


def perturb(v, bias=0.):
    """Real tensor intervention on a reloaded isolated candidate."""
    data = copy.deepcopy(MODEL)
    delta = v-W[:, PRICE]
    w, b = W.copy(), B - ANCHOR*delta
    w[:, PRICE] = v
    out = D.copy()
    out[1] += bias
    data['network'].update(w1=w.tolist(), b1=b.tolist(), b2=out.tolist())
    serialized = gzip.compress(json.dumps(data, sort_keys=True, allow_nan=False,
                                          separators=(',', ':')).encode(), mtime=0)
    actor = CTX.deploy['NumpyPolicy'](json.loads(gzip.decompress(serialized)))
    assert np.array_equal(actor.network['w2'], V)
    assert all(np.array_equal(actor.network[k], a) for k, a in [('w1', w), ('b1', b), ('b2', out)])
    return actor, digest(data['network'])


def fit(training):
    A, Y = [], []
    for p in training:
        anchor = copy.deepcopy(p)
        anchor['read_price'][0] = ANCHOR
        for s in [CTX.initial(anchor), *successful(anchor)]:
            h = evaluate(encoded(anchor, s))[0]
            A.extend(V * (1 - h*h))
            Y.extend([0., -float(s['tick'] == 0), 0., 0.])
    A, Y = np.array(A), np.array(Y)
    col = W[:, PRICE]
    y = Y - A @ col
    H = A.T @ A / len(y) + 2**-16 * np.eye(48)
    b = A.T @ y / len(y)
    radius = (5/8)*(1 - 2**-40)/np.sqrt(1+ANCHOR**2)
    def solve(lam):
        return np.linalg.solve(H+lam*np.eye(48), b)
    lo, hi = 0., 1.
    assert np.linalg.norm(solve(hi)) <= radius
    for _ in range(72):
        lam = (lo+hi)/2
        if np.linalg.norm(solve(lam)) <= radius:
            hi = lam
        else:
            lo = lam
    d = solve(hi)
    m, v, u = np.zeros(48), np.zeros(48), np.zeros(48)
    for t in range(1, 2049):
        grad = 2*(H @ u-b)
        m, v = .9*m + .1*grad, .999*v + .001*grad**2
        u -= .01*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
        u *= min(1., radius/max(np.linalg.norm(u), 1e-30))
    models, info = {}, {}
    for label, delta in [('e6', np.zeros(48)), ('direct', d), ('adam', u)]:
        actor, receipt = perturb(col + delta)
        n = actor.network
        norm = sum(np.sum((n[k]-BASE.network[k])**2) for k in n)**.5
        assert norm <= 5/8
        models[label] = actor
        info[label] = dict(radius=float(norm), sha256=receipt, changed=sum(
            int(np.count_nonzero(n[k] != BASE.network[k])) for k in n),
            train_loss=float(np.mean((A @ delta - y)**2) + 2**-16 * delta @ delta),
            multiplier=float(hi) if label == 'direct' else None)
    assert info['direct']['train_loss'] <= info['adam']['train_loss'] + 1e-12
    for name, direction in zip(('forward', 'clamp', 'reverse'), (1., 0., -1.)):
        for price in worlds.DOMAIN['read_price']:
            models[name, price] = perturb(np.zeros(48), direction*(ANCHOR - price))[0]
    return models, info


def costs(test, models):
    fields = ('e6',) + ARMS_FEE
    slopes = {k: [] for k in fields}
    changes = {k: [] for k in fields}
    for p in test:
        data, masks = {k: [] for k in fields}, []
        for price in (.01, .12):
            pub = copy.deepcopy(p)
            pub['read_price'][0] = price
            states = [CTX.initial(pub), *successful(pub)]
            masks = [CTX.legal(pub, s) for s in states]
            for key in fields:
                data[key].append([evaluate(encoded(pub, s), models[key] if key in models else
                    models[key, price if s['tick'] == 0 else ANCHOR])[1] for s in states])
        for key in fields:
            low, high = map(np.array, data[key])
            slopes[key].append((high-low)/.11)
            changes[key].append(np.stack([actions(masks, low), actions(masks, high)]))
    result = {}
    target = np.zeros((3, 4))
    target[0, 1] = -1.
    for key in fields:
        s = np.array(slopes[key])
        a = np.array(changes[key])
        err = s-target
        result[key] = dict(rms=float(np.mean(err**2)**.5),
            root_slopes=s[:, 0].mean(0).tolist(), root_mae=abs(err[:, 0]).mean(0).tolist(),
            after_mae=abs(err[:, 1:]).mean((0, 1)).tolist(),
            root_switch=int(np.sum(a[:, 0, 0] != a[:, 1, 0])),
            after_switch=int(np.sum(a[:, 0, 1:] != a[:, 1, 1:])),
            price_increases_READ_score=int((s[:, 0, 1] > 0).sum()),
            high_price_induces_READ=int(np.sum((a[:, 0, 0] != 2) & (a[:, 1, 0] == 2))))
    assert result['forward']['rms'] < 1e-12
    return result


def alternate(s):
    # A just-completed successful read has two legal successors with equal mask.
    assert s['history'][-1]['observation_tick'] == s['tick']
    other = copy.deepcopy(s)
    other['history'][-1]['observation'] ^= 1
    other['last_symbol'] *= -1
    return other


def physical_models():
    tables, _ = ex.physiology()
    raw = copy.deepcopy(MODEL)
    raw['core']['raw'][4:6] = [0., 0.]
    inputs = {'raw': CTX.deploy['NumpyPolicy'](raw)}
    for name, source in [('absorb', 'absorbing_hit'), ('reset', 'zero_reset_centers')]:
        model = CTX.deploy['NumpyPolicy'](MODEL)
        model.tables = tables[source]
        inputs[name] = model
    return inputs


def physical_features(p, s, past, future):
    # The filtering model and the forecasting model may differ.
    mass, _, pub = past.represent(p, s)
    t = s['tick']
    targets = [min(t+1, 6), min(t+2, 6), 6]
    probs = {t: mass @ future.mask}
    v = mass
    for j in range(t, 6):
        v = v @ future.tables[p['duration'][j], p['drive'][j]]
        probs[j+1] = v @ future.mask
    return np.r_[pub, mass, np.concatenate([probs[j] for j in targets])]


def decompose(p, s, physics):
    x = encoded(p, s)
    assert np.array_equal(x, physical_features(p, s, BASE, BASE))
    z = evaluate(x)[1]
    out = {}
    for name in ('reset', 'absorb'):
        donor = physics[name]
        both = physical_features(p, s, donor, donor)
        assert np.array_equal(both, encoded(p, s, donor))
        full = evaluate(both)[1]
        out[name+'_past'] = evaluate(physical_features(p, s, donor, BASE))[1]
        out[name+'_future'] = evaluate(physical_features(p, s, BASE, donor))[1]
        out[name+'_both'] = full
        out[name+'_belief'] = np.r_[z[:3], full[3]]
        out[name+'_q'] = np.r_[full[:3], z[3]]
    return out


def structural(test, physics):
    rows = {k: [] for k in ARMS_PHYS}
    for p in test:
        for s in successful(p):
            base = evaluate(encoded(p, s))[1]
            pick = lambda v: choose(CTX.legal(p, s), scores(v))
            for k, z in decompose(p, s, physics).items():
                rows[k].append([*z - base, pick(z) != pick(base)])
    results = {k: dict(switched=int(np.sum(np.array(v)[:, 4])),
                       mean_abs_delta=np.mean(abs(np.array(v)[:, :4]), axis=0).tolist())
               for k, v in rows.items()}
    for name in ('absorb', 'reset'):
        both, a, b = [np.array(rows[name+'_'+k])[:, :4] for k in ('both', 'past', 'future')]
        results[name+'_interaction_mean_abs'] = abs(both-a-b).mean(0).tolist()
    return results


def plan(p, rank, random_ids, physics, models):
    decisions = {}
    def calculate(s):
        state = context.canonical(s)
        if state in decisions:
            return decisions[state]
        mask = CTX.legal(p, s)
        x = encoded(p, s)
        h, z = evaluate(x)
        q = scores(z)
        assert np.array_equal(q, BASE.predict(p, s)['q'])
        assert np.array_equal(q, physics['raw'].predict(p, s)['q'])
        act = choose(mask, q)
        row = dict.fromkeys(ARMS, act)
        def update(label, out):
            row[label] = choose(mask, scores(out))

        if len(s['history']) == 1 and s['history'][0]['observation_tick'] == s['tick']:
            u, y = evaluate(encoded(p, alternate(s)))
            update('opposite', y)
            update('belief', np.r_[z[:3], y[3]])
            update('q', np.r_[y[:3], z[3]])
            row['swap'] = choose(mask, q[[0, 1, 2, 3, 5, 4]])
            for label, ids in [('top12', rank[:12]), ('omit12', rank[12:]),
                               ('random12', random_ids), ('empty', rank[:0])]:
                replaced = h.copy()
                replaced[ids] = u[ids]
                update(label, V @ replaced + D)
            assert row['empty'] == act
            for label, out in decompose(p, s, physics).items():
                update(label, out)
        for key in ARMS_FEE:
            price = p['read_price'][0] if s['tick'] == 0 else ANCHOR
            model = models[key] if key in models else models[key, price]
            # Use the actual NumPy Actor after a checkpoint round trip.
            row[key] = choose(mask, model.predict(p, s)['q'])
        if s['tick'] == 6:
            fee = F(s['charges'])
            shift = float(worlds.risk.terms(fee, F(1))[1])
            for k in ARMS_END:
                adjusted = q.copy()
                if 'bank' in k:
                    p1 = x[83]
                    adjusted[4:] = (1-2*p1, 2*p1-1)
                if 'stop' in k:
                    adjusted[4:] -= shift
                row[k] = choose(mask, adjusted)
        decisions[state] = row
        return row

    table = {}
    for name in ARMS:
        choice = {}
        def visit(s):
            key = context.canonical(s)
            if key in choice:
                return
            a = choice[key] = calculate(s)[name]
            if a not in TERMINAL:
                for child in children(p, s, a):
                    visit(child)
        visit(CTX.initial(p))
        table[name] = choice
    assert table['e6'] == table['empty'] == table['raw']
    return p, table, None


def failure_prefix(p, start, end):
    s, fee = CTX.initial(p), F(0)
    while s['tick'] < end:
        a = 2 if s['tick'] == start else (3 if s['broken'] else 1)
        child = children(p, s, a)[0]  # fail if and only if observation due
        fee += F(child['charges']-s['charges'])
        s = child
    assert s['budget'] == 2 and not s['history'] and not s['broken'] and s['pending'] is None
    assert abs(float(fee) - s['charges']) < 1e-14
    return s, fee


def branch_dist(p, s, oracle, c):
    if len(c) == 1:
        return [F(1)]
    tick = s['tick']
    obs = oracle.belief(s) @ oracle.transitions[tick] @ oracle.emissions[tick]
    f = p['failure_probability']
    raw = [F(f)] + [F(float((1-f)*v)) for v in obs]
    assert abs(float(sum(raw))-1) < 1e-11
    return [v/sum(raw) for v in raw]


def support(p, s, fee, oracle):
    # eta=1, Bellman row before subtracting the common eta/4.
    p1 = F(oracle.posterior(s))
    utility = lambda gross: gross-fee-5*max(fee-gross-1, F(0))
    row = {0: utility(0), 4: p1*utility(-1)+(1-p1)*utility(1),
           5: p1*utility(1)+(1-p1)*utility(-1)}
    for a in (1, 2, 3):
        if CTX.legal(p, s)[a]:
            next_states = children(p, s, a)
            weights = branch_dist(p, s, oracle, next_states)
            row[a] = sum(w*max(support(p, child, fee+F(child['charges']-s['charges']), oracle).values())
                         for w, child in zip(weights, next_states, strict=True) if w)
    return {a: v-F(1, 100) for a, v in row.items()}


def fee_aliases(test, law):
    stats = {}
    for tick in (4, 6):
        examples = []
        for index, p in enumerate(test):
            if not p['failure_probability'] or p['read_price'][0] == p['read_price'][1]:
                continue
            oracle = CTX.Oracle(p, law, MODEL['confusion'])
            (s, fee), (t, cost) = [failure_prefix(p, i, tick) for i in (0, 1)]
            assert {**s, 'charges': t['charges']} == t
            x0, x1 = (encoded(p, a) for a in (s, t))
            assert np.flatnonzero(x0 != x1).tolist() == [3]
            assert np.array_equal(evaluate(x0)[0], evaluate(x1)[0])
            assert np.array_equal(BASE.predict(p, s)['q'], BASE.predict(p, t)['q'])
            left = support(p, s, fee, oracle)
            right = support(p, t, cost, oracle)
            shared = {k: (v+right[k])/2 for k, v in left.items()}
            gap = (max(left.values())+max(right.values()))/2 - max(shared.values())
            assert gap >= 0
            examples.append((gap, index, fee, cost, left, right, shared))
        assert examples
        gap, idx, fee, cost, left, right, shared = max(examples)
        stats[tick] = dict(pairs=len(examples), incompatible=sum(e[0] > 0 for e in examples),
            paired_conditional_bound=float(sum(e[0] for e in examples)/len(examples)),
            different_masks=0, max_gap=float(gap),
            witness=dict(index=idx, fees=[float(fee), float(cost)], gap_exact=str(gap),
                         first={k: float(v) for k, v in left.items()},
                         second={k: float(v) for k, v in right.items()},
                         forced={k: float(v) for k, v in shared.items()}))
    return stats


def metrics(plans, rows, law):
    result = {}
    for name in ARMS:
        worlds_changed = sum(r[1][name] != r[1]['e6'] for r in plans)
        pooled = worlds.pool([r[law, name] for r in rows], F(1))
        result[name] = dict(worlds_changed=worlds_changed,
                            **{field: float(pooled[field]) for field in SCORES})
    return result


def bootstrap(rows, law, result, reps):
    n = len(rows)
    draws = np.random.default_rng(SEEDS['bootstrap']).multinomial(n, [1/n]*n, size=reps)/n
    def estimate(label):
        pmf = [r[law, label] for r in rows]
        support = sorted({r for x in pmf for r in x['payoff']})
        m = np.zeros((n, len(support)))
        idx = {z: i for i, z in enumerate(support)}
        for i, x in enumerate(pmf):
            for r, prob in x['payoff'].items():
                m[i, idx[r]] = float(prob)
        r = np.array(support, dtype=float)
        calls = np.array([float(x['calls']) for x in pmf])
        def J(weights):
            pm = weights @ m
            tail = -20*(np.minimum(pm, np.maximum(.05 - (pm.cumsum(1)-pm), 0)) @ r)
            return pm @ r - tail/4 - (weights @ calls)/100
        assert abs(J(np.full((1, n), 1/n))[0] - result[label]['J']) < 1e-11
        return np.concatenate([J(w) for w in np.array_split(draws, 16)])

    boot = {k: estimate(k) for k in ('e6', 'direct', 'adam', 'forward', 'opposite',
                                    'top12', 'omit12', 'random12', 'belief', 'q', 'swap')}
    compare = [(k, 'e6') for k in boot if k != 'e6'] + [
        ('direct', 'adam'), ('top12', 'random12'), ('belief', 'q')]
    return {a+'-'+b: dict(delta=result[a]['J']-result[b]['J'],
                           paired_95=np.quantile(boot[a]-boot[b], [.025, .975]).tolist())
            for a, b in compare}


def run(smoke=False):
    train = worlds.sample(712307 if smoke else SEEDS['calibration'], 8 if smoke else 128, 'causal_train')
    test = worlds.sample(712309 if smoke else SEEDS['heldout'], 12 if smoke else 512, 'causal_test')
    signatures = [digest({k: p[k] for k in worlds.DOMAIN}) for p in train+test]
    assert len(set(signatures)) == len(signatures)
    rank, weights, random = ranked(train)
    models, fit_info = fit(train)
    physics = physical_models()
    obs = observe(test, rank, random)
    phys = structural(test, physics)
    effects = costs(test, models)
    plans = [plan(p, rank, random[12][0], physics, models) for p in test]
    sealed = digest([r[:2] for r in plans])
    seal_each = {name: digest([r[1][name] for r in plans]) for name in ARMS}
    assert seal_each['e6'] == seal_each['raw'] == seal_each['empty']
    g.eval_init()  # independent parameters are read only after policy selection
    # Reuse the pinned exact rational path evaluator under our intervention labels.
    with patch.object(g, 'LABELS', ARMS):
        rows = [g.score(r)[0] for r in plans]
    assert sealed == digest([r[:2] for r in plans])
    metrics_by_law = {}
    reps = 32 if smoke else 2048
    for name, law in zip(ex.LAWS, (g.OWN, g.NOMINAL)):
        table = metrics(plans, rows, name)
        assert table['e6'] == table['raw'] == table['empty']
        metrics_by_law[name] = dict(summary=table,
            bootstrap_J=bootstrap(rows, name, table, reps), aliases=fee_aliases(test, law))
    return dict(smoke=smoke, versions=dict(python=sys.version.split()[0],
                numpy=np.__version__, scipy=ex.scipy.__version__),
                script=sha256(Path(__file__).read_bytes()).hexdigest(),
                e6=sha256(g.E6).hexdigest(), seeds=SEEDS if not smoke else {**SEEDS, 'calibration':712307,
                'heldout':712309}, heldout=len(test), training=len(train), bootstrap_replicates=reps,
                worlds_sha256=digest(signatures), plans_sha256=sealed, arm_sha256=seal_each,
                output_order=COLS, train_rank=rank.tolist(), train_scores=weights.tolist(),
                random12=random[12][0].tolist(), observation=obs, physical=phys, price=effects,
                fit=fit_info, evaluation=metrics_by_law, adopted=False)


if __name__ == '__main__':
    assert sys.argv[1:] in ([], ['--smoke'])
    print(json.dumps(run(bool(sys.argv[1:])), indent=2, sort_keys=True, allow_nan=False))
