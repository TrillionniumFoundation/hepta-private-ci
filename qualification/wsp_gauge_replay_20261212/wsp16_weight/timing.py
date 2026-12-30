"""Post-study CPU repair cost, excluding source training and checkpoint I/O."""
import csv, json, platform, time
import evaluate as ev
from evaluate import OUT, tr, load, np, edit
import radius

def compare(model, repair, val):
    A, b, W, c = model
    r = tr.features(model, repair)
    v = tr.features(model, val)
    k = int(np.argmin(tr.score(r[1], tr.predict(r, (W, c)))))
    return tr.choose(tr.adam(*r, W, c, k, ev.EPOCHS), v, (W, c))


def measure(fn, count):
    start = time.process_time_ns()
    for _ in range(count):
        fn()
    return (time.process_time_ns() - start) / count / 1.e6


def main():
    # Selection and test predictions have already been computed. Timing does
    # not depend on winner, gain or gate status.
    assert (OUT / 'results' / 'paired.csv').exists()
    _, designs = ev.sealed()
    rows = []
    for item in designs:
        if item['seed'] != ev.study.SEEDS[0] or item['target'] < 0:
            continue
        raw = load(OUT / 'closed' / (item['key'] + '.npz'))
        model = tuple(t.astype('f') for t in raw)
        repair, val = ev.labeled(item['dataset'])
        for name, count, fn in (
            ('adaptive', 3, lambda: edit.edit(*model)),
            ('radius', 3, lambda: radius.edit(*model)),
            ('bp_row', 1, lambda: compare(model, repair, val)),
            ('bp_full', 1, lambda: ev.choose_full(model, repair, val))):
            wall = measure(fn, count)
            rows.append(dict(key=item['key'], method=name, cpu_ms=wall))
    assert len(rows) == 240
    tr.save_csv(OUT / 'results' / 'timing.csv', rows)
    stats = {label: np.percentile([r['cpu_ms'] for r in rows if r['method'] == label],
                                [10., 50., 90.]).tolist() for label in sorted({r['method'] for r in rows})}
    data = {'python': platform.python_version(), 'numpy': np.__version__, 'ms_p10_p50_p90': stats}
    ev.write(OUT / 'results' / 'timing.json', data)
    print(data, flush=True)


if __name__ == '__main__':
    main()
