"""Nested source election at a fixed R14 query and mode schedule."""
import hashlib
import itertools
import json
import sys

from heads import (HERE, R14, F, N, X, build, np, readout, teachers, t)
from r15gate import assign, choose, context, priors, replay, reward
from nested import counsel, occupied, third_level
from preview import features, learn, pack, unpack
from compact import adjustment, conditional, confidence, robust, visible
from route import decode, encode, sparse
from report import hindsight, paired, scores
from train import multi, grammar


def robust_controls(tr, te, table, main, scheduled, peers, seed):
    # Selected responses alone, serialized independently from the ablation matrix.
    weights = [readout(tr[t[tr] == peer]) for peer in peers]
    assert np.array_equal(sparse(te, weights, main), replay(te, table, main))
    copies = {}
    migrated, partial = [], []
    for j, head in enumerate(weights):
        action = np.where(scheduled >= 0, 2*j + scheduled % 2, -1)
        copies[f'copy{j}'] = replay(te, table, action)
        package = pack(head[:, :-1])
        migrated.append(decode(encode(np.pad(X[te] @ unpack(package), ((0, 0), (0, 1))))))
        small = np.full_like(table[0], -65537.0)
        small[:, :8] = X[te] @ unpack(package[:8*(4 + X.shape[1])]) * 16384
        # Wait even when all available nonempty proposals need unavailable fields.
        partial.append(small)
    out = dict(copies)
    out['fold_best'] = max(copies.values(), key=lambda y: reward(y, y[:, 4] >= 0).sum())
    out['migrate'] = replay(te, np.array(migrated), main)
    out['partial'] = replay(te, np.array(partial), main)
    strict = np.array(partial)
    strict[:, :, grammar.index('L')] = -65535.0
    out['mandatory'] = replay(te, strict, main)
    assert np.all(out['mandatory'][(main >= 0) & (main % 2 == 1), 1])
    for j in range(3):
        for kind, array in [('migrate', migrated), ('partial', partial), ('mandatory', strict)]:
            out[f'{kind}{j}'] = replay(te, np.asarray(array), copies[f'copy{j}'][:, 4])
    for k in range(12):
        x = main.copy()
        rng = np.random.default_rng(seed * 100 + k)
        for m in (0,1):
            issued = (main >= 0) & (main % 2 == m)
            x[issued] = rng.permutation(main[issued])
        assert sorted(x) == sorted(main)
        out[f'swap{k}'] = replay(te, table, x)
    return out


def routing(tr, te, table, pay, p, peers, mode, gain, sketch, availability, all_arms, seed):
    schedule = choose(p, [True] * 3)
    out = {'R14': replay(te, table, schedule)}

    def store(key, action):
        assert np.array_equal(action >= 0, schedule >= 0)
        assert np.array_equal(action % 2, schedule % 2)
        out[key] = replay(te, table, action)

    pred = confidence(tr, te, peers, sketch, mode, gain, schedule, 8, False, availability)
    for key, values in robust(pred, gain, mode, tr, peers):
        store(key, assign(values.repeat(2, axis=1), schedule))
    main = out['gap8'][:, 4]
    out.update(robust_controls(tr, te, table, main, schedule, peers, seed))
    if all_arms:
        for scale in (2, 4, 8):
            weighted = gain * (1 + (scale-1)*multi[tr, None])
            for key, values in robust(pred, weighted, mode, tr, peers):
                if key in ('gap8', 'fraction8', 'mean8', 'strength8'):
                    store(f'M{scale}_{key}', assign(values.repeat(2, axis=1), schedule))
        for key, values in priors(pay, p, peers, tr, te):
            store('P_' + key, assign(values, schedule))
        for key, choice in counsel(tr, gain, mode, te, schedule):
            store('Q_' + key, choice)
        for width in (4, 8, 16):
            for shared in (False, True):
                key = f'{width}_{shared}'
                a = learn(tr, te, peers, sketch, mode, gain, schedule, width, shared)
                store('S_' + key, a)
                b = confidence(tr, te, peers, sketch, mode, gain, schedule, width, shared, availability)
                store('C_' + key, assign(b.repeat(2, axis=1), schedule))
                if width == 8:
                    for name, v in adjustment(b, gain, mode, tr, peers):
                        store(f'A_{key}_{name}', assign(v.repeat(2, axis=1), schedule))
        for name, v in conditional(pred, gain, mode, tr, peers, te, schedule):
            store('D_' + name, assign(v.repeat(2, axis=1), schedule))
    return out


def train(all_arms):
    inner = {key: third_level(*key) for key in itertools.combinations(range(5), 2)}
    availability = visible()
    for hh in range(5):
        mem = build(hh)
        sketch = features(hh)
        for n, (source, h, tr, te) in enumerate(F):
            if h == hh:
                print(source, h, file=sys.stderr, flush=True)
                table, pay, p, peers = context(mem, source, h, tr, te)
                mode, gain = occupied(h, tr, peers, mem, inner)
                yield te, routing(tr, te, table, pay, p, peers, mode, gain, sketch,
                                  availability, all_arms, n)


def summarize(folds):
    results = {}
    seen = np.zeros(N, int)
    for te, rows in folds:
        seen[te] += 1
        assert not results or rows.keys() == results.keys()
        for key, y in rows.items():
            if key not in results:
                results[key] = np.empty((N,5), int)
            results[key][te] = y
    assert np.all(seen == 1)
    digest = {k: hashlib.sha256(y.astype('<i4').tobytes()).hexdigest() for k,y in results.items()}
    old = json.loads((R14/'results.json').read_text())
    assert digest['R14'] == old['digest']['7']
    for j in range(3):
        assert digest[f'copy{j}'] == old['digest'][f'copy{j}']
    for label in ('copy', 'migrate', 'partial', 'mandatory'):
        results[label + '_best'] = hindsight([results[f'{label}{j}'] for j in range(3)])
    values = {k:scores(y) for k,y in results.items()}
    values['shuffle'] = np.mean([values[f'swap{k}'] for k in range(12)], axis=0)
    keys = ['R14', 'copy_best', 'fold_best', 'gap', 'gap8', 'fraction8', 'shuffle',
            'migrate', 'migrate_best', 'partial', 'partial_best', 'mandatory', 'mandatory_best']
    main = results['gap8'][:,4]
    return dict(local={k:paired(values[k], values[k+'_best'])
                       for k in ('partial', 'mandatory', 'migrate')},
                totals={k:np.round(v.sum(0), 5).tolist() for k,v in values.items()},
                digest=digest,
                paired={k: paired(values['gap8'], values[k]) for k in keys},
                groups={s: {k:np.round(values[k][t == s].sum(0), 5).tolist()
                            for k in keys} for s in teachers},
                edges={s:np.bincount(main[t == s]//2 + 1, minlength=4).tolist() for s in teachers},
                switched=int(np.count_nonzero(main != results['gap'][:, 4])))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    all_arms = '--full' in sys.argv
    result = summarize(train(all_arms))
    if '--verify' in sys.argv:
        expected = json.loads((HERE/'results.json').read_text())
        if not all_arms:
            for key in ('totals', 'digest'):
                expected[key] = {k: expected[key][k] for k in result[key]}
        assert result == expected
        print('ok')
    else:
        print(json.dumps(result, sort_keys=True, separators=(',',':')))
