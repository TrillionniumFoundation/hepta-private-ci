"""Summaries and dependence-aware comparisons after plans and selections freeze."""
import csv, json, itertools
from evaluate import OUT, tr, study, digest, panels, np, PANELS

RESULTS = OUT / 'results'
COMPARE = ('r15', 'height_only', 'mass_only', 'fixed_bias', 'bp_row', 'bp_head',
           'bp_full', 'bias_grid', 'protected')


def aggregate(rows):
    avg = lambda key: float(np.mean([float(r[key]) for r in rows]))
    tot = lambda key: sum(int(r[key]) for r in rows)
    return dict(n=len(rows), edited=sum(int(r['changes']) > 0 for r in rows), correct=tot('correct_row'),
                passed=tot('passed'), breaches=tot('breach'),
                harmful=sum(float(r['gain']) < -1.e-10 for r in rows), ba=avg('ba'),
                gain=avg('gain'), target_gain=avg('target_gain') if rows[0]['keep'] != '100' else '',
                worst_drop=max(float(r['worst_drop']) for r in rows), mean_drop=avg('worst_drop'),
                loss=avg('loss'), loss_change=avg('loss_change'), changed_params=avg('changes'), flips=avg('flips'))


def paired(rows, panel, keep):
    km = sorted(set(r['key'] for r in rows))
    meta = {r['key']: r for r in rows}
    methods = ('adaptive', *COMPARE)
    rng = np.random.default_rng(126141 + keep)
    boot = np.zeros((4001, len(methods)))
    for ds in study.DATASETS:
        y = panels(ds)[panel][1]
        delta = np.zeros((len(y), len(methods)))
        for key in km:
            if meta[key]['dataset'] != ds:
                continue
            with np.load(OUT / 'diff' / (key + '.npz'), allow_pickle=False) as archive:
                for j, method in enumerate(methods):
                    delta[:, j] += archive[panel + '_' + method]
        # Every image is sampled jointly across seeds, methods and targets in its stratum.
        for cls in range(10):
            x = delta[y == cls]
            patterns, counts = np.unique(x, axis=0, return_counts=True)
            draws = np.vstack([counts, rng.multinomial(len(x), counts/len(x), size=4000)])
            boot += draws @ patterns * (10. / (len(x) * len(km)))
    for i, method in enumerate(COMPARE, start=1):
        diff = boot[:, 0] - boot[:, i]
        lo, hi = np.percentile(diff[1:], [2.5, 97.5])
        seeds = []
        for seed in study.SEEDS:
            def mean(label):
                return np.mean([float(r['gain']) for r in rows if r['method'] == label and int(r['seed']) == seed])
            seeds.append(mean('adaptive') - mean(method))
        seeds = np.array(seeds)
        np.testing.assert_allclose(diff[0], seeds.mean(), atol=1.e-11)
        # Low resolution. This is a sensitivity analysis, not a claim of significance.
        signs = np.asarray(list(itertools.product((-1, 1), repeat=len(seeds))))
        p = np.mean(np.abs(signs @ seeds) >= abs(seeds.sum()) - 1.e-10)
        yield dict(panel=panel, keep=keep, compared_to=method, adaptive_minus_other=diff[0],
                   image_low=lo, image_high=hi, seed_min=seeds.min(), seed_max=seeds.max(),
                   seeds_won=int(sum(seeds > 1.e-10)), seed_sign_flip_p=p)


def main():
    audit = json.loads((RESULTS / 'audit.json').read_text())
    assert digest(RESULTS / 'paired.csv') == audit['paired_sha256']
    with (RESULTS / 'paired.csv').open(newline='') as f:
        table = list(csv.DictReader(f))
    summary, intervals = [], []
    for panel in PANELS:
        for keep in (1, 5, 20, 100):
            data = [r for r in table if r['panel'] == panel and int(r['keep']) == keep]
            for ds in ('both', *study.DATASETS):
                for method in sorted(set(r['method'] for r in data)):
                    block = [r for r in data if r['method'] == method and (ds == 'both' or ds == r['dataset'])]
                    assert len(block) == (40 if keep == 100 else 80) // (1 if ds == 'both' else 2)
                    summary.append(dict(panel=panel, dataset=ds, keep=keep, method=method, **aggregate(block)))
            if keep != 100:
                intervals.extend(paired(data, panel, keep))
    tr.save_csv(RESULTS / 'summary.csv', summary)
    tr.save_csv(RESULTS / 'paired_intervals.csv', intervals)
    print('summary.csv', digest(RESULTS / 'summary.csv'), flush=True)


if __name__ == '__main__':
    main()
