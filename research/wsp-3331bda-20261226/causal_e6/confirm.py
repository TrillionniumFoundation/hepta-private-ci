"""Independent, frozen confirmation of signed circuit selection and static price edits."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from unittest.mock import patch

import study as c
from study import BASE, CTX, V, D, F, g, np, context, worlds, choose, children, scores, digest
from scipy.sparse import csr_matrix

HERE = Path(__file__).resolve().parent
assert sha256((HERE/'CONFIRM.md').read_bytes()).hexdigest() == (
    '035221b29c03c3841b586e7060e639d2a4adb77c01adbae3256a870c9480028d')
assert sha256(Path(c.__file__).read_bytes()).hexdigest() == (
    '345d9d38a9b8921d5b9896cc85c487a1cc40854a2a42a112816aebed8ddfb925')
SEED, BOOT, N = 764110423, 764111273, 2048
DYNAMIC = ('forward', 'clamp', 'reverse')
PRICES = ('direct', 'adam') + DYNAMIC


def select(train):
    matrices = []
    for p in train:
        a, b, mask = c.matched(p)
        diff = c.evaluate(b)[0] - c.evaluate(a)[0]
        matrices.append((V * diff)[[*mask[1:4], True], :])
    data = np.vstack(matrices)
    gram = data.T @ data / len(data)
    ids = set(range(48))
    def loss(chosen):
        x = np.ones(48)
        x[sorted(chosen)] = 0
        return float(x @ gram @ x)
    selected = set()
    trace = [loss(selected)]
    for _ in range(12):
        score, i = min((loss(selected | {j}), j) for j in sorted(ids-selected))
        selected.add(i)
        trace.append(score)
    for _ in range(256):
        score, a, b = min((loss((selected-{i}) | {j}), i, j) for i in sorted(selected)
                          for j in sorted(ids-selected))
        if score >= trace[-1]-1e-14:
            break
        selected = (selected-{a}) | {b}
        trace.append(score)
    assert abs(np.mean(data[:, sorted(ids-selected)].sum(1)**2)-trace[-1]) < 1e-12
    return np.array(sorted(selected)), trace


def matched_test(samples, groups):
    counters = {name: Counter() for name in groups}
    for p in samples:
        a, b, mask = c.matched(p)
        valid = [*mask[1:4], True]
        for x, y in ((a, b), (b, a)):
            h, z = c.evaluate(x)
            u, t = c.evaluate(y)
            before, after = (choose(mask, scores(v)) for v in (z, t))
            for name, selected in groups.items():
                hidden = h.copy()
                hidden[selected] = u[selected]
                out = V @ hidden + D
                act = choose(mask, scores(out))
                stat = counters[name]
                stat['changed'] += int(before != after)
                stat['same'] += int(before == after)
                stat['hit'] += int(before != after and act == after)
                stat['false_change'] += int(before == after and act != after)
                stat['sq'] += float(np.sum((out[valid]-t[valid])**2))
                stat['n'] += sum(valid)
    for stat in counters.values():
        stat['legal_rms'] = (stat.pop('sq')/stat.pop('n'))**.5
    return counters


def plan(p, groups, models):
    actions = {}
    for label in (*groups, *PRICES):
        table = {}
        def visit(s):
            key = context.canonical(s)
            if key in table:
                return
            if label in groups:
                h = c.evaluate(c.encoded(p, s))[0]
                if len(s['history']) == 1 and s['history'][0]['observation_tick'] == s['tick']:
                    u = c.evaluate(c.encoded(p, c.alternate(s)))[0]
                    ids = groups[label]
                    h[ids] = u[ids]
                q = scores(V @ h + D)
                if label == 'e6':
                    assert np.array_equal(q, BASE.predict(p, s)['q'])
            else:
                price = c.ANCHOR if s['tick'] else p['read_price'][0]
                actor = models[label, price] if label in DYNAMIC else models[label]
                q = actor.predict(p, s)['q']
            a = table[key] = choose(CTX.legal(p, s), q)
            if a not in c.TERMINAL:
                for child in children(p, s, a):
                    visit(child)
        visit(CTX.initial(p))
        actions[label] = table
    return p, actions, None


def evaluate(rowset, labels, law, draws):
    n = len(rowset)
    data, boots = {}, {}
    for label in labels:
        rows = [r[law, label] for r in rowset]
        pooled = worlds.pool(rows, F(1))
        data[label] = {k: float(pooled[k]) for k in c.SCORES}
        data[label]['worlds_mean_decreased'] = sum(
            sum(r*prob for r, prob in row['payoff'].items()) <
            sum(r*prob for r, prob in ref[law, 'e6']['payoff'].items()) - F(1, 10**12)
            for row, ref in zip(rows, rowset))
        if label in ('clamp', 'reverse'):
            continue
        rewards = sorted({r for row in rows for r in row['payoff']})
        mapping = {r: j for j, r in enumerate(rewards)}
        values, indices, ptr = [], [], [0]
        for row in rows:
            for r, prob in row['payoff'].items():
                values.append(float(prob))
                indices.append(mapping[r])
            ptr.append(len(values))
        matrix = csr_matrix((values, indices, ptr), shape=(n, len(rewards)))
        rv = np.array(rewards, dtype=float)
        calls = np.array([float(row['calls']) for row in rows])
        def calc(w):
            mix = (matrix.T @ w.T).T
            use = np.minimum(mix, np.maximum(.05 - (mix.cumsum(1)-mix), 0.))
            return mix @ rv + 5 * (use @ rv) - (w @ calls)/100
        assert abs(calc(np.full((1, n), 1/n))[0] - data[label]['J']) < 1e-11
        boots[label] = np.concatenate([calc(x) for x in np.array_split(draws, 32)])
    pairs = [(k, 'e6') for k in boots if k != 'e6'] + [('direct', 'adam'),
        ('joint', 'top12'), ('joint', 'opposite'), ('joint', 'random12')]
    change = {u+'-'+v: dict(delta=data[u]['J']-data[v]['J'],
              paired_95=np.quantile(boots[u]-boots[v], [.025, .975]).tolist()) for u, v in pairs}
    return dict(scores=data, bootstrap_J=change)


def run():
    train = worlds.sample(c.SEEDS['calibration'], 128, 'causal_train')
    previous = worlds.sample(c.SEEDS['heldout'], 512, 'causal_test')
    models, info = c.fit(train)
    first = json.loads((HERE/'results.json').read_text())
    assert info == first['fit']
    rank, _, random = c.ranked(train)
    joint, trace = select(train)
    groups = dict(e6=rank[:0], opposite=rank, top12=rank[:12], random12=random[12][0],
                  joint=joint, omit_joint=np.setdiff1d(rank, joint))
    assert groups['random12'].tolist() == first['random12']
    assert rank.tolist() == first['train_rank']
    test = worlds.sample(SEED, N, 'causal_confirm')
    signatures = [digest({k: p[k] for k in worlds.DOMAIN}) for p in train+previous+test]
    assert len(set(signatures)) == len(signatures)
    matched = matched_test(test, groups)
    plans = [plan(p, groups, models) for p in test]
    seal = digest([record[:2] for record in plans])
    arm_seals = {label: digest([record[1][label] for record in plans]) for label in plans[0][1]}
    g.eval_init()
    with patch.object(g, 'LABELS', tuple(arm_seals)):
        rows = [g.score(record)[0] for record in plans]
    assert digest([record[:2] for record in plans]) == seal
    draws = np.random.default_rng(BOOT).multinomial(N, [1/N]*N, size=2048)/N
    return dict(seed=SEED, n=N, bootstrap=BOOT, draws=len(draws), signed_ids=joint.tolist(),
                calibration_loss_trace=trace, matched=matched, source=sha256(Path(__file__).read_bytes()).hexdigest(),
                first_sha256=sha256((HERE/'results.json').read_bytes()).hexdigest(),
                plans_sha256=seal, arm_seals=arm_seals, worlds_sha256=digest(signatures),
                fit=info, adopted=False, evaluation={k: evaluate(rows, arm_seals, k, draws) for k in c.ex.LAWS})


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
