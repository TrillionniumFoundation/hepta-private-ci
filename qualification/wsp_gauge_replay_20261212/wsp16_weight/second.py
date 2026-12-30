"""Execute the six-seed follow-up without modifying R16's source or first sample."""
import os, sys, json, csv, itertools
import freeze
import evaluate
import radius
import report
from freeze import HERE, digest, write, load, np
from cohort import OUT, tr, DATASETS
from cohort2 import SEEDS, CLEAN, TOTAL

EXTRA = ['radius.py', 'second.py', 'cohort2.py', 'second_protocol.md']
COMPARE = ('adaptive', 'half', 'radius_low', 'radius_wide', 'r15', 'bp_row', 'bp_head',
           'bp_full', 'bias_grid', 'protected')


def dependency_hashes():
    return {f: digest(HERE / f) for f in EXTRA}


def seal():
    path = OUT / 'sealed.json'
    if path.exists():
        raise FileExistsError(path)
    table = {}
    for file in sorted((OUT / 'open').glob('*.npz')):
        item = freeze.decisions(file)
        model = load(file)
        for name, kwargs in [('radius', {}), ('radius_low', {'spectral': False}),
                             ('radius_wide', {'relax': True}),
                             ('wide_unbounded', {'relax': True, 'cap': False})]:
            row, d, diagnostics = radius.bounded(*model, **kwargs)
            item['plans'][name] = (row, d, 0.)
            if name == 'radius':
                item['budget'] = diagnostics
                assert row == item['plans']['adaptive'][0]
                if row >= 0:
                    assert diagnostics['translated'] <= diagnostics['radius'] + 1.e-10
        table[file.stem] = item
    assert len(table) == TOTAL
    write(path, {'programs': freeze.sources(), 'additional': dependency_hashes(),
                 'cohort': digest(OUT / 'cohort.json'), 'cases': table})
    print('sealed.json', digest(path), flush=True)


def inspect():
    frozen = json.loads((OUT / 'sealed.json').read_text())
    assert frozen['additional'] == dependency_hashes()
    meta = json.loads((OUT / 'cohort.json').read_text())
    assert meta['target_sweep_seeds'] == SEEDS and meta['clean_seeds'] == CLEAN
    assert meta['num_models'] == TOTAL and meta['generator'] == digest(HERE / 'cohort2.py')


def check():
    plans, design = evaluate.sealed()
    for item in design:
        name = item['key']
        row, dose, _ = plans[name]['plans']['radius']
        k = int(item['permutation'][row]) if row >= 0 else -1
        A, b, W, c = load(OUT / 'closed' / (name + '.npz'))
        V = W.copy()
        V[:, 0] *= .5
        split = (np.vstack((A, 2. * A[0], -np.ones(A.shape[1]))), np.r_[b, 2. * b[0], -1.],
                 np.c_[V, W[:, 0] * .25, np.arange(len(W))], c)
        for model, t in (((A, b, W, c), 1.), ((A, b, W * 8., c * 8.), 8.), (split, 1.)):
            i, d, _ = radius.bounded(*model)
            assert i == k
            np.testing.assert_allclose(d, dose * t, rtol=1.e-10, atol=1.e-10)
        expected = c.copy()
        if k >= 0:
            expected[k] += dose
        np.testing.assert_allclose(radius.edit(A, b, W, c), expected, atol=1.e-10, rtol=1.e-10)


def confidence(rows, panel, keep):
    meta = {r['key']: r for r in rows}
    methods = ('radius', *COMPARE)
    rng = np.random.default_rng(345023 + keep)
    boot = np.zeros((4001, len(methods)))
    for ds in DATASETS:
        y = evaluate.panels(ds)[panel][1]
        delta = np.zeros((len(y), len(methods)))
        for key in sorted(meta):
            if meta[key]['dataset'] != ds:
                continue
            with np.load(OUT / 'diff' / (key + '.npz'), allow_pickle=False) as archive:
                for j, method in enumerate(methods):
                    delta[:, j] += archive[panel + '_' + method]
        for cls in range(10):
            x = delta[y == cls]
            patterns, counts = np.unique(x, axis=0, return_counts=True)
            draws = np.vstack([counts, rng.multinomial(len(x), counts/len(x), size=4000)])
            boot += draws @ patterns * (10. / (len(x) * len(meta)))
    for i, other in enumerate(COMPARE, start=1):
        diff = boot[:, 0] - boot[:, i]
        lo, hi = np.percentile(diff[1:], [2.5, 97.5])
        per_seed = []
        for seed in SEEDS:
            def metrics(method):
                return np.mean([[float(r[k]) for k in ('gain', 'breach', 'passed')] for r in rows
                                if r['method'] == method and int(r['seed']) == seed], axis=0)
            per_seed.append(metrics('radius') - metrics(other))
        gain, breaches, success = np.asarray(per_seed).T
        np.testing.assert_allclose(diff[0], gain.mean(), atol=1.e-11)
        signs = np.asarray(list(itertools.product((-1, 1), repeat=len(SEEDS))))
        def signflip(d):
            return np.mean(np.abs(signs @ d) >= abs(d.sum()) - 1.e-10)
        yield dict(panel=panel, keep=keep, compared_to=other, radius_minus_other=diff[0],
                   image_low=lo, image_high=hi, seed_min=gain.min(), seed_max=gain.max(),
                   seeds_won=int(sum(gain > 1.e-10)), seed_sign_flip_p=signflip(gain),
                   breach_count_change=round(breaches.sum() * 20), seeds_fewer_breaches=int(sum(breaches < 0)),
                   breach_seed_sign_flip_p=signflip(breaches), pass_count_change=round(success.sum() * 20),
                   seeds_more_passes=int(sum(success > 0)), pass_seed_sign_flip_p=signflip(success))


def summary():
    results = OUT / 'results'
    audit = json.loads((results / 'audit.json').read_text())
    assert audit['paired_sha256'] == digest(results / 'paired.csv')
    with (results / 'paired.csv').open(newline='') as f:
        table = list(csv.DictReader(f))
    summary, intervals = [], []
    for panel in evaluate.PANELS:
        for keep in (1, 5, 20, 100):
            data = [r for r in table if r['panel'] == panel and int(r['keep']) == keep]
            for ds in ('both', *DATASETS):
                for method in sorted(set(r['method'] for r in data)):
                    rows = [r for r in data if r['method'] == method and (ds == 'both' or ds == r['dataset'])]
                    assert len(rows) == (60 if keep == 100 else 120) // (1 if ds == 'both' else 2)
                    summary.append(dict(panel=panel, dataset=ds, keep=keep,
                                        method=method, **report.aggregate(rows)))
            if keep != 100:
                intervals.extend(confidence(data, panel, keep))
    tr.save_csv(results / 'summary.csv', summary)
    tr.save_csv(results / 'paired_intervals.csv', intervals)
    audit.update({'additional': dependency_hashes(), 'radius_equivariance': True,
                  'summary_sha256': digest(results / 'summary.csv')})
    audit['masked_predictions_match_before_and_after'] = 'checked for original adaptive'
    write(results / 'audit.json', audit)


if __name__ == '__main__':
    action = sys.argv[1]
    if action != 'freeze':
        inspect()
    if action == 'freeze':
        seal()
    elif action == 'select':
        evaluate.select()
    elif action == 'evaluate':
        check()
        evaluate.evaluate()
    elif action == 'report':
        check()
        summary()
    else:
        raise ValueError(action)
