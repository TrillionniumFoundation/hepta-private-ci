"""Apply the frozen T choices to fixed panels. No search or optimization."""
import sys, json
from pathlib import Path
from replay import (np, sha, HERE, OUT, SAMPLE, PIN, HISTORY, save_csv, read, calibration,
                    scenarios, REGIMES)
from roots import programs


def load():
    assert sha(SAMPLE) == PIN
    seal = json.loads((OUT / 'sealed.json').read_text())
    assert seal['sources'] == programs()
    assert seal['directions_sha256'] == sha(OUT / 'direction_picks.json')
    assert seal['root_table_sha256'] == sha(OUT / 'all_roots.csv')
    records = seal['policies']
    assert len(records) == 9
    return records


def summary(rows, keys, label):
    for regime in REGIMES:
        for family in ('zero', 'single', 'opposed'):
            sub = [r for r in rows if r['regime'] == regime and r['family'] == family and r['panel'] in keys]
            assert len(sub) == 12 * len(keys)
            decisions = [r for r in sub if r['lag'] == 1 and r['fee'] == 0.]
            assert len(decisions) == len(keys)
            yield dict(panel=label, regime=regime, family=family, scenarios=len(sub),
                       calls=sum(r['calls'] for r in decisions), puts=sum(r['puts'] for r in decisions),
                       both_panels=sum(r['both'] for r in decisions), full=sum(r['missing'] == 0 for r in sub),
                       max_missing=max(r['missing'] for r in sub), passed=sum(r['absolute'] for r in sub),
                       strict=sum(r['strict'] for r in sub), worst_cash=min(r['cash_worst'] for r in sub),
                       worst_ndu=min(r['ndu_worst'] for r in sub),
                       worst_relative=min(r['relative_worst'] for r in sub))


def run(label, path, keys, expected_sha):
    if not label.isalnum() or len(set(keys)) != len(keys) or not keys.isalpha():
        raise ValueError('invalid labels')
    records = load()
    assert sha(path) == expected_sha
    rows, panels = [], []
    with np.load(SAMPLE, allow_pickle=False) as base, np.load(path, allow_pickle=False) as data:
        for k in keys:
            x = read(data, k, base)
            rows.extend(scenarios(x, base, records))
            panels.append(dict(panel=k, slots=x.slots, observed=x.n, days=len(x.starts),
                               sample_sha256=expected_sha, plan_sha256=sha(OUT / 'sealed.json')))
    grouped = [r for key in keys for r in summary(rows, key, key)]
    if len(keys) > 1:
        grouped += list(summary(rows, keys, label))
    save_csv(OUT / f'{label}_panels.csv', panels)
    save_csv(OUT / f'{label}_scenarios.csv', rows)
    save_csv(OUT / f'{label}_summary.csv', grouped)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run('development', SAMPLE, 'T', PIN)
        run('history', SAMPLE, HISTORY, PIN)
    elif len(sys.argv) == 5:
        run(sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        raise ValueError('usage: audit.py group sample.npz panels sha256')
