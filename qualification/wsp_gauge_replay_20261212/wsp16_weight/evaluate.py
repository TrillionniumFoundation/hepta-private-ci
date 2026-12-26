"""After freeze, select labeled alternatives. Only then evaluate held-out panels."""
import os, sys, json, hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from collections import defaultdict

for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True
import numpy as np
from freeze import ROOT, load, digest, sources, write, edit
import cohort as study
from cohort import OUT, IMG, tr

EPOCHS = (1, 2, 4, 8, 16, 32, 64, 128)
LEARNED = ('bp_row', 'bp_head', 'bp_full', 'protected', 'bias_grid')
PANELS = ('internal', 'official')


def sealed():
    plan = json.loads((OUT / 'sealed.json').read_text())
    assert plan['programs'] == sources()
    assert plan['cohort'] == digest(OUT / 'cohort.json')
    cohort = json.loads((OUT / 'cohort.json').read_text())
    assert cohort['closed_design'] == digest(OUT / 'closed' / 'design.json')
    design = json.loads((OUT / 'closed' / 'design.json').read_text())
    for m in design:
        key = m['key']
        assert m['masked_sha256'] == plan['cases'][key]['sha256'] == digest(OUT / 'open' / (key + '.npz'))
        assert m['raw_sha256'] == digest(OUT / 'closed' / (key + '.npz'))
    tr.verify(IMG)
    return plan['cases'], design


@lru_cache(maxsize=2)
def labeled(ds):
    x, y, _, _, r, v = tr.parts(IMG, ds)
    return (x[r], y[r]), (x[v], y[v])


def fit_all(model, repair):
    """Adam from the identical source using every parameter, including biases."""
    x, y = repair
    x = x.astype('f') / np.float32(255.)
    assert len(y) == 200
    rng = np.random.RandomState(20261118)
    params = [v.copy() for v in model]
    first = [np.zeros_like(v) for v in model]
    second = [np.zeros_like(v) for v in model]
    step = 0
    for epoch in range(1, max(EPOCHS) + 1):
        for ids in np.split(tr.torch_order(rng, len(y)), 4):
            A, b, W, c = params
            u = x[ids]
            h = np.maximum(0., u @ A.T + b)
            logits = h @ W.T + c
            p = np.exp(logits - logits.max(1, keepdims=True))
            p /= p.sum(1, keepdims=True)
            p[np.arange(len(ids)), y[ids]] -= 1.
            p /= len(ids)
            d = (p @ W) * (h > 0.)
            step += 1
            for j, g in enumerate((d.T @ u, d.sum(0), p.T @ h, p.sum(0))):
                first[j] = .9 * first[j] + .1 * g
                second[j] = .999 * second[j] + .001 * g * g
                params[j] -= .001 * (first[j] / (1. - .9**step)) / (np.sqrt(second[j] / (1. - .999**step)) + 1.e-8)
        if epoch in EPOCHS:
            yield f'adam_{epoch}', tuple(v.copy() for v in params)


def choose_full(model, repair, validation):
    def score(candidate):
        return tr.score(validation[1], tr.predict(tr.features(candidate, validation), candidate[2:]))
    source = score(model)
    best, selected, choice = None, model, ''
    for name, cand in fit_all(model, repair):
        rec = score(cand)
        norm = np.sqrt(sum(float(np.sum((a - b)**2)) for a, b in zip(model, cand)))
        rank = (round(float(rec.mean()), 14), -norm)
        if tr.gate(source, rec) and (best is None or rank > best):
            best, selected, choice = rank, cand, name
    return choice, selected


def select_one(args):
    key, ds = args
    repair, validation = labeled(ds)
    model = tuple(v.astype('f') for v in load(OUT / 'closed' / (key + '.npz')))
    A, b, W, c = model
    r = tr.features(model, repair)
    v = tr.features(model, validation)
    k = int(np.argmin(tr.score(r[1], tr.predict(r, (W, c)))))
    # Appending ones makes the intercept a learnable coefficient in bp_head.
    ones = np.ones((len(r[0]), 1), dtype='f')
    joint = np.c_[W, c]
    head = ((name, w[:, :-1], w[:, -1]) for name, w, _ in tr.adam(
        np.c_[r[0], ones], r[1], joint, np.zeros_like(c), None, EPOCHS))
    menus = {'bp_row': tr.adam(*r, W, c, k, EPOCHS),
             'bp_head': head,
             'protected': tr.protected(*r, W, c, k),
             'bias_grid': ((name, w, d) for name, w, d in tr.scalar(W, c, k, True) if name != '6.0')}
    alternatives = {}
    for method, menu in menus.items():
        choice, pair, _, _, count = tr.choose(menu, v, (W, c))
        assert count == 9
        alternatives[method] = (choice, (A, b, *pair))
    alternatives['bp_full'] = choose_full(model, repair, validation)
    saved = {}
    metadata = {}
    for name in LEARNED:
        choice, values = alternatives[name]
        for label, val in zip('AbWc', values):
            saved[name + '_' + label] = val
        metadata[name] = {'choice': choice, 'detected': k if name in ('bp_row', 'protected', 'bias_grid') else -2}
    path = OUT / 'selected' / (key + '.npz')
    np.savez(path, **saved)
    return key, {'choices': metadata, 'sha256': digest(path), 'n_repair': len(repair[1]), 'n_val': len(validation[1])}


def parallel(worker, jobs):
    with ProcessPoolExecutor(max_workers=int(os.environ.get('FIT_WORKERS', '2'))) as pool:
        for i, item in enumerate(pool.map(worker, jobs)):
            if (i + 1) % 40 == 0:
                print(worker.__name__, i + 1, flush=True)
            yield item


def select():
    _, design = sealed()
    folder = OUT / 'selected'
    folder.mkdir(exist_ok=False)
    selected = dict(parallel(select_one, [(d['key'], d['dataset']) for d in design]))
    write(OUT / 'selected.json', {'frozen': digest(OUT / 'sealed.json'), 'cases': selected})
    print('selected.json', digest(OUT / 'selected.json'), flush=True)


@lru_cache(maxsize=2)
def panels(ds):
    x, y, _, h, *_ = tr.parts(IMG, ds)
    return {name: (u.astype(float) / 255., v) for name, (u, v) in
            zip(PANELS, ((x[h], y[h]), tr.images(IMG / ds, 't10k')))}


def scores(z, y):
    pred = z.argmax(1)
    loss = np.logaddexp.reduce(z, axis=1) - z[np.arange(len(y)), y]
    return pred, tr.score(y, pred == y), float(tr.score(y, loss).mean())


def check_geometry(model, masked, perm, plan):
    A, b, W, c = model
    base = edit.geometry(*model)
    for original, disguised in zip(base, edit.geometry(*masked)):
        np.testing.assert_allclose(original[perm] if isinstance(original, np.ndarray) else original,
                                   disguised, rtol=1.e-10, atol=1.e-10)
    k, delta = edit.plan(base)
    row, d, _ = plan['adaptive']
    assert k == (int(perm[row]) if row >= 0 else -1)
    np.testing.assert_allclose(delta, d, atol=1.e-10, rtol=1.e-10)
    # Duplicate a filter along its positive ray, append a dead channel, test
    # temperature equivariance and check the public edit API for consistency.
    V = W.copy()
    V[:, 0] *= .25
    split = (np.vstack((A, 4. * A[0], -np.ones(A.shape[1]))), np.r_[b, 4. * b[0], -1.],
             np.c_[V, .75 * W[:, 0] / 4., np.arange(len(W))], c)
    for variant, factor in ((split, 1.), ((A, b, W * 8., c * 8.), 8.)):
        k1, d1 = edit.plan(edit.geometry(*variant))
        assert k1 == k
        np.testing.assert_allclose(d1, delta * factor, rtol=1.e-10, atol=1.e-10)
    c2 = edit.edit(*model)
    residual = np.zeros(len(c))
    if k >= 0:
        residual[k] = d
    np.testing.assert_allclose(c2 - c, residual, rtol=1.e-10, atol=1.e-10)


def evaluate_one(args):
    metadata, frozen, selected = args
    key, ds = metadata['key'], metadata['dataset']
    perm = np.array(metadata['permutation'])
    target = metadata['target']
    source = load(OUT / 'closed' / (key + '.npz'))
    masked = load(OUT / 'open' / (key + '.npz'))
    A, b, W, c = source
    A1, b1, W1, c1 = masked
    check_geometry(source, masked, perm, frozen['plans'])
    saved = OUT / 'selected' / (key + '.npz')
    assert digest(saved) == selected['sha256']
    learned = {}
    with np.load(saved, allow_pickle=False) as f:
        for name in LEARNED:
            learned[name] = tuple(f[name + '_' + t].astype(float) for t in 'AbWc')
    policies = {}
    for name, (row, d, alpha) in frozen['plans'].items():
        k = int(perm[row]) if row >= 0 else -1
        w, bias = W.copy(), c.copy()
        if k >= 0:
            bias[k] += d
            w[k] += alpha * (W[k] - W.mean(axis=0))
        policies[name] = (k, (A, b, w, bias), float(d), 'direct' if k >= 0 else '')
    for name, params in learned.items():
        sel = selected['choices'][name]
        policies[name] = (sel['detected'], params, '', sel['choice'])
    rows = []
    differences = {}
    for panel, (X, y) in panels(ds).items():
        H = np.maximum(0., X @ A.T + b)
        Z = H @ W.T + c
        z1 = np.maximum(0., X @ A1.T + b1) @ W1.T + c1
        np.testing.assert_allclose((Z - Z.mean(1, keepdims=True))[:, perm],
                                   z1 - z1.mean(1, keepdims=True), atol=1.e-9, rtol=1.e-9)
        pred0, rec0, loss0 = scores(Z, y)
        assert np.array_equal(perm[z1.argmax(1)], pred0)
        for name, (k, params, dose, choice) in policies.items():
            a, bias, w, d = params
            h = np.maximum(0., X @ a.T + bias) if name == 'bp_full' else H
            z = h @ w.T + d
            pred, rec, loss = scores(z, y)
            if name == 'adaptive':
                if k >= 0:
                    assert np.all(pred[pred0 == k] == k) and np.all(pred[pred != pred0] == k)
                    z1[:, frozen['plans'][name][0]] += dose
                assert np.array_equal(perm[z1.argmax(1)], pred)
            differences[panel + '_' + name] = (pred == y).astype(np.int8) - (pred0 == y).astype(np.int8)
            loss_max = max(0., float((rec0 - rec).max()))
            rows.append(dict(key=key, dataset=ds, seed=metadata['seed'], target=target, keep=metadata['keep'],
                panel=panel, method=name, diagnosed=k, choice=choice, dose=dose,
                changes=sum(int(np.count_nonzero(u != v)) for u, v in zip(source, params)),
                flips=int(np.sum(pred0 != pred)), correct_row=int(k >= 0 and k == target),
                ba=100 * float(rec.mean()), gain=100 * float((rec - rec0).mean()),
                target_gain=100 * float(rec[target] - rec0[target]) if target >= 0 else '',
                loss=loss, loss_change=loss - loss0, worst_drop=100 * loss_max,
                breach=int(round(loss_max, 14) > .02), passed=int(tr.gate(rec0, rec))))
    np.savez_compressed(OUT / 'diff' / (key + '.npz'), **differences)
    return rows


def evaluate():
    frozen, design = sealed()
    sel = json.loads((OUT / 'selected.json').read_text())
    assert sel['frozen'] == digest(OUT / 'sealed.json')
    (OUT / 'diff').mkdir(exist_ok=False)
    jobs = [(d, frozen[d['key']], sel['cases'][d['key']]) for d in design]
    rows = [r for rr in parallel(evaluate_one, jobs) for r in rr]
    tr.save_csv(OUT / 'results' / 'paired.csv', rows)
    write(OUT / 'results' / 'audit.json', {'sources': sources(), 'plans_sha256': digest(OUT / 'sealed.json'),
          'supervised_sha256': digest(OUT / 'selected.json'), 'models': len(design), 'num_rows': len(rows),
          'cohort': json.loads((OUT / 'cohort.json').read_text()),
          'labeled_repair': sorted({v['n_repair'] for v in sel['cases'].values()}),
          'labeled_validation': sorted({v['n_val'] for v in sel['cases'].values()}),
          'equivalent_under_permutations_scaling_common_shift_clone_and_dead_neuron': True,
          'positive_temperature_equivariant': True, 'masked_predictions_match_before_and_after': True,
          'paired_sha256': digest(OUT / 'results' / 'paired.csv')})


if __name__ == '__main__':
    {'select': select, 'evaluate': evaluate}[sys.argv[1]]()
