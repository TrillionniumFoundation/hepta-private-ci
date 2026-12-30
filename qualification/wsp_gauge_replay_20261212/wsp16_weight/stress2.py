"""Exploratory distribution shifts and severity ordering on the follow-up sample.

Never alters the frozen proposals or ranks new proposals using these results.
"""
from functools import lru_cache
from collections import defaultdict
import csv, json
import second as follow
import evaluate as ev
from evaluate import OUT, IMG, tr, np, load, digest, write

DIRECT = ('adaptive', 'half', 'radius', 'radius_low', 'r15')
LABEL = ('bp_row', 'bp_full', 'protected')
PROBES = ('normal', 'dim', 'shift_right')


def severity(table, design):
    by = defaultdict(dict)
    for row in design:
        if row['target'] < 0:
            continue
        case = table[row['key']]
        scores = np.asarray(case['height']) ** .7 * np.asarray(case['mass']) ** .3
        a, b = np.sort(scores)[:2]
        severity = min(np.log(.80 / a), np.log(b / a))
        by[row['dataset'], row['seed'], row['target']][row['keep']] = severity
    result = []
    for ds in ('both', *follow.DATASETS):
        v = np.array([[v[rate] for rate in (1, 5, 20)] for k, v in by.items()
                      if ds == 'both' or ds == k[0]])
        result.append(dict(dataset=ds, n=len(v), median_scores=np.median(v, axis=0).tolist(),
                           rank_1_over_5=int(np.sum(v[:, 0] > v[:, 1])),
                           rank_5_over_20=int(np.sum(v[:, 1] > v[:, 2])),
                           strictly_ordered=int(np.sum((v[:, 0] > v[:, 1]) & (v[:, 1] > v[:, 2])))))
    return result


@lru_cache(maxsize=1)
def inputs(ds):
    X, y = tr.images(IMG / ds, 't10k')
    X = X.astype(float) / 255.
    Z = np.zeros_like(X).reshape(-1, 28, 28)
    Z[:, :, 1:] = X.reshape(-1, 28, 28)[:, :, :-1]
    return ((X, y), (.75 * X, y), (Z.reshape(X.shape), y))


def stress_one(job):
    m, frozen, selected = job
    key, ds = m['key'], m['dataset']
    source = load(OUT / 'closed' / (key + '.npz'))
    A, b, W, c = source
    saved = OUT / 'selected' / (key + '.npz')
    assert digest(saved) == selected['sha256']
    models = {}
    with np.load(saved, allow_pickle=False) as f:
        for name in LABEL:
            models[name] = tuple(f[name + '_' + t].astype(float) for t in 'AbWc')
    for name in DIRECT:
        row, step, alpha = frozen['plans'][name]
        w, d = W.copy(), c.copy()
        if row >= 0:
            k = m['permutation'][row]
            d[k] += step
            w[k] += alpha * (W[k] - W.mean(0))
        models[name] = (A, b, w, d)
    rows = []
    for panel, (X, y) in zip(PROBES, inputs(ds)):
        H = np.maximum(0., X @ A.T + b)
        baseline = tr.score(y, (H @ W.T + c).argmax(1) == y)
        for label, (a, offset, w, d) in models.items():
            hidden = np.maximum(0., X @ a.T + offset) if label == 'bp_full' else H
            rec = tr.score(y, (hidden @ w.T + d).argmax(1) == y)
            loss = max(0., (baseline - rec).max() * 100.)
            rows.append(dict(key=key, dataset=ds, keep=m['keep'], probe=panel, method=label,
                 passed=int(tr.gate(baseline, rec)), gain=float((rec - baseline).mean() * 100.),
                 base=float(baseline.mean() * 100.), drop=float(loss), breach=int(round(loss, 12) > 2.)))
    return rows


def main():
    follow.inspect()
    frozen, design = ev.sealed()
    sel = json.loads((OUT / 'selected.json').read_text())
    assert sel['frozen'] == digest(OUT / 'sealed.json')
    results = OUT / 'results'
    audit = json.loads((results / 'audit.json').read_text())
    assert digest(results / 'paired.csv') == audit['paired_sha256']
    with (results / 'paired.csv').open(newline='') as f:
        truth = {(r['key'], r['method']): r for r in csv.DictReader(f) if r['panel'] == 'official'}
    write(results / 'severity.json', severity(frozen, design))
    jobs = [(d, frozen[d['key']], sel['cases'][d['key']]) for d in design]
    rows = [row for run in ev.parallel(stress_one, jobs) for row in run]
    summary = []
    for r in rows:
        if r['probe'] == 'normal':
            expected = truth[r['key'], r['method']]
            assert r['passed'] == int(expected['passed']) and r['breach'] == int(expected['breach'])
            np.testing.assert_allclose(r['gain'], float(expected['gain']), atol=1.e-10)
    for keep in (1, 5, 20, 100):
        for probe in PROBES:
            for name in (*DIRECT, *LABEL):
                group = [r for r in rows if r['keep'] == keep and r['probe'] == probe and r['method'] == name]
                summary.append(dict(keep=keep, probe=probe, method=name, n=len(group),
                    base=np.mean([r['base'] for r in group]), passed=sum(r['passed'] for r in group),
                    breaches=sum(r['breach'] for r in group), harmful=sum(r['gain'] < -1.e-10 for r in group),
                    worst_drop=max(r['drop'] for r in group), gain=np.mean([r['gain'] for r in group])))
    tr.save_csv(results / 'stress.csv', rows)
    tr.save_csv(results / 'stress_summary.csv', summary)


if __name__ == '__main__':
    main()
