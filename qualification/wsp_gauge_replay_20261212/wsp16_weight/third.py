"""Frozen one-row comparison with nominal and shifted test inputs."""
import sys, json, itertools, csv
import freeze, evaluate as ev
import cohort3, cohort2, stress2, activity, radius
from freeze import HERE, digest, load, write, edit, np
from cohort import OUT, DATASETS, tr

EXTRA = ('cohort2.py', 'cohort3.py', 'radius.py', 'activity.py', 'second.py',
         'report.py', 'stress2.py', 'third.py', 'third_protocol.md')
LABEL = ('bp_full', 'bp_row', 'protected')
PROBES = stress2.PROBES


def extra():
    return {f: digest(HERE / f) for f in EXTRA}


def seal():
    dest = OUT / 'sealed.json'
    if dest.exists():
        raise FileExistsError(dest)
    records = {}
    for f in sorted((OUT / 'open').glob('*.npz')):
        model = load(f)
        k, d, _ = radius.bounded(*model)
        j, dose = edit.plan(edit.geometry(*model))
        assert k == j
        zeros = np.zeros(len(model[1]))
        plans = {'radius': (k, d, zeros), 'adaptive': (k, dose, zeros), 'half': (k, .5 * dose, zeros),
                 **activity.policies(*model)}
        records[f.stem] = {'sha256': digest(f),
                           'plans': {label: (i, bias, weight.tolist()) for label, (i, bias, weight) in plans.items()}}
    assert len(records) == cohort3.TOTAL
    write(dest, {'programs': freeze.sources(), 'additional': extra(), 'cohort': digest(OUT / 'cohort.json'),
                 'cases': records})
    print('sealed.json', digest(dest), flush=True)


def inspect():
    plan = json.loads((OUT / 'sealed.json').read_text())
    assert plan['additional'] == extra()
    meta = json.loads((OUT / 'cohort.json').read_text())
    assert meta['generator'] == digest(HERE / 'cohort3.py')
    assert meta['target_sweep_seeds'] == cohort3.SEEDS and meta['clean_seeds'] == cohort3.CLEAN


def one(args):
    m, frozen, selected = args
    ds, key = m['dataset'], m['key']
    perm = np.asarray(m['permutation'])
    raw = load(OUT / 'closed' / (key + '.npz'))
    A, b, W, c = raw
    A1, b1, W1, c1 = load(OUT / 'open' / (key + '.npz'))
    # Recompute row edits only to test functional equivalence, never to replace
    # a masked decision. All actual direct scores apply the sealed coefficients.
    normal = activity.policies(*raw)
    for name, (row, bias, delta) in normal.items():
        j, d, dw = frozen['plans'][name]
        assert row == (int(perm[j]) if j >= 0 else -1)
        np.testing.assert_allclose(d, bias, atol=1.e-10, rtol=1.e-10)
        assert np.min(dw) >= 0. and d >= 0.
    saved = OUT / 'selected' / (key + '.npz')
    assert digest(saved) == selected['sha256']
    with np.load(saved, allow_pickle=False) as archive:
        alternatives = {label: tuple(archive[label + '_' + t].astype(float) for t in 'AbWc') for label in LABEL}
    rows = []
    for panel, (X, y) in zip(PROBES, stress2.inputs(ds)):
        H = np.maximum(0., X @ A.T + b)
        Z = H @ W.T + c
        pred = Z.argmax(1)
        baseline = tr.score(y, pred == y)
        H1 = np.maximum(0., X @ A1.T + b1)
        assert np.array_equal(pred, perm[(H1 @ W1.T + c1).argmax(1)])
        decisions = {}
        predictions = {}
        for label, (row, bias, dw) in frozen['plans'].items():
            k = int(perm[row]) if row >= 0 else -1
            increment = H1 @ np.asarray(dw) + bias
            if label in normal:
                normal_row, normal_bias, normal_dw = normal[label]
                np.testing.assert_allclose(increment, H @ normal_dw + normal_bias,
                                           atol=1.e-10, rtol=1.e-10)
            if label == 'certified':
                assert np.max(increment) <= frozen['plans']['radius'][1] + 1.e-10
            if k < 0:
                new, changed = pred, 0
                assert not increment.any()
            else:
                updated = Z.copy()
                updated[:, k] += increment
                new = updated.argmax(1)
                assert np.all(new[new != pred] == k) and np.all(new[pred == k] == k)
                changed = int(np.count_nonzero(dw)) + int(bias != 0.)
            predictions[label] = new
            decisions[label] = (k, changed)
        assert not np.any((predictions['certified'] != pred) & (predictions['radius'] == pred))
        for name, (a, offset, w, d) in alternatives.items():
            hidden = np.maximum(0., X @ a.T + offset) if name == 'bp_full' else H
            predictions[name] = (hidden @ w.T + d).argmax(1)
            changes = sum(int(np.count_nonzero(x != z)) for x, z in zip(raw, alternatives[name]))
            decisions[name] = (selected['choices'][name]['detected'], changes)
        for name, z in predictions.items():
            rec = tr.score(y, z == y)
            loss = max(0., float((baseline - rec).max()))
            k, changes = decisions[name]
            rows.append(dict(key=key, dataset=ds, seed=m['seed'], target=m['target'], keep=m['keep'],
                probe=panel, method=name, diagnosed=k, changes=changes, edited=int(changes > 0),
                flips=int(np.sum(z != pred)), correct_row=int(k >= 0 and k == m['target']),
                base=100 * float(baseline.mean()), ba=100 * float(rec.mean()),
                gain=100 * float((rec - baseline).mean()), worst_drop=loss * 100,
                breach=int(round(loss, 14) > .02), passed=int(tr.gate(baseline, rec))))
    return rows


def evaluate():
    frozen, design = ev.sealed()
    sel = json.loads((OUT / 'selected.json').read_text())
    assert sel['frozen'] == digest(OUT / 'sealed.json')
    jobs = [(d, frozen[d['key']], sel['cases'][d['key']]) for d in design]
    rows = [r for group in ev.parallel(one, jobs) for r in group]
    assert len(rows) == 12 * len(PROBES) * cohort3.TOTAL
    results = OUT / 'results'
    tr.save_csv(results / 'paired.csv', rows)
    write(results / 'audit.json', {'sources': freeze.sources(), 'additional': extra(),
        'cohort': json.loads((OUT / 'cohort.json').read_text()), 'plans_sha256': digest(OUT / 'sealed.json'),
        'supervised_sha256': digest(OUT / 'selected.json'), 'paired_sha256': digest(results / 'paired.csv'),
        'models': len(design), 'num_rows': len(rows), 'masked_effects_match': True,
        'target_monotonicity': True, 'certified_changes_subset_of_radius': True})


def aggregate(block):
    avg = lambda key: float(np.mean([float(r[key]) for r in block]))
    tot = lambda key: sum(int(r[key]) for r in block)
    return dict(n=len(block), edited=tot('edited'), correct=tot('correct_row'), passed=tot('passed'),
                breaches=tot('breach'), harmful=sum(float(r['gain']) < -1.e-10 for r in block),
                base=avg('base'), ba=avg('ba'), gain=avg('gain'),
                worst_drop=max(float(r['worst_drop']) for r in block), mean_drop=avg('worst_drop'),
                changed_params=avg('changes'), flips=avg('flips'))


def paired(block):
    signs = np.asarray(list(itertools.product((-1, 1), repeat=len(cohort3.SEEDS))))
    for other in ('strict_bias', 'radius', 'adaptive', 'half', 'certified', 'homogeneous',
                  'loose_activity', 'quarter', *LABEL):
        seeds = []
        for seed in cohort3.SEEDS:
            def metrics(name):
                rows = [r for r in block if int(r['seed']) == seed and r['method'] == name]
                assert len(rows) == 20
                return np.mean([[float(r[k]) for k in ('gain', 'breach', 'passed')] for r in rows], axis=0)
            seeds.append(metrics('activity') - metrics(other))
        for title, diff in zip(('gain', 'breach', 'passed'), np.asarray(seeds).T):
            p = np.mean(np.abs(signs @ diff) >= abs(diff.sum()) - 1.e-10)
            yield dict(reference=other, endpoint=title, mean_delta=diff.mean(), seed_median=np.median(diff),
                       seed_low=diff.min(), seed_high=diff.max(), seed_sign_flip_p=p)


def report():
    results = OUT / 'results'
    audit = json.loads((results / 'audit.json').read_text())
    assert digest(results / 'paired.csv') == audit['paired_sha256']
    with (results / 'paired.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    stats, effects = [], []
    for panel in PROBES:
        for keep in (1, 5, 20, 100):
            block = [r for r in rows if r['probe'] == panel and int(r['keep']) == keep]
            for ds in ('both', *DATASETS):
                for method in sorted(set(r['method'] for r in block)):
                    records = [r for r in block if r['method'] == method and (ds == 'both' or r['dataset'] == ds)]
                    assert len(records) == (120 if ds == 'both' else 60)
                    stats.append(dict(probe=panel, dataset=ds, keep=keep, method=method, **aggregate(records)))
            if keep != 100:
                effects.extend(dict(probe=panel, keep=keep, **r) for r in paired(block))
    tr.save_csv(results / 'summary.csv', stats)
    tr.save_csv(results / 'paired_effects.csv', effects)


if __name__ == '__main__':
    action = sys.argv[1]
    if action != 'freeze':
        inspect()
    {'freeze': seal, 'select': ev.select, 'evaluate': evaluate, 'report': report}[action]()
