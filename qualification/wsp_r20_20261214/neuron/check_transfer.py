"""Check held-period controls using the independently replayed committed choice."""
from recheck import independent_fit, scalar
from joint_credit import (design_choice, inputs, prepared, paths, summarize, np, Path,
                          argparse, json, check, replace, totals, fit, menu)


def run(path):
    _, p, _ = inputs(path)
    _, form, lam = design_choice(p['fit'], p['B'])[0]
    direct = fit(p['fit'], form, lam)[0]
    alternate, exact = independent_fit(p['fit'], form, lam)
    for k in 'WXZ':
        p[k+'_C'] = p[k+'_all'].sub(np.unique(p['C'].dates))
    summary = json.loads(Path(__file__).with_name('transfer.json').read_text())['flip_4']
    pair = summary['choices']['each']
    feedback_off = replace(alternate, side=-alternate.side)
    models = {'exact_knots': exact, 'float32':replace(alternate, mean=alternate.mean.astype('f4').astype(float),
              side=alternate.side.astype('f4').astype(float))}
    records = {}
    for k, row in summary['replay']['each'].items():
        x = p[k]
        old, wealth = scalar(x, alternate, pair, 'flip')
        ref = paths(x, prepared(x, direct, 'flip'), [pair])[0]
        check(np.array_equal(old, ref))
        check(np.max(abs(totals(x, ref[None])[0].sum(0)-wealth)) < 1.e-10)
        check(abs(wealth[5,0]-row[2]) < 1.e-10 and abs(wealth[5,1]-row[3]) < 1.e-10)
        metrics = summarize(x, old)
        check(metrics['passes_del_012'] == row[5:] and metrics['max_holes'] == row[4])
        no, _ = scalar(x, feedback_off, pair, 'no_feedback')
        same, _ = scalar(x, alternate, pair, 'full')
        mirrored, _ = scalar(x.mirror(), alternate, pair, 'flip')
        check(np.array_equal(mirrored, -old))
        record = {'matches': int(ref.size), 'worst_by_delete_count': metrics['minima_del_012'],
                  'no_credit_changes': int((no != ref).sum()),
                  'no_credit_passes': summarize(x, no)['passes_del_012'],
                  'no_flip_passes': summarize(x, same)['passes_del_012']}
        for name, mdl in models.items():
            obs, _ = scalar(x, mdl, pair, 'flip')
            record[name+'_changes'] = int((obs != ref).sum())
        records[k] = record
    return records


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    print(json.dumps(run(ap.parse_args().archive), allow_nan=False, indent=2))
