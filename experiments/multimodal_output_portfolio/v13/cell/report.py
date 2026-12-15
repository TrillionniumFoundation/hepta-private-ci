"""Recompute the decision and paired differences directly from saved predictions."""
import json
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
DEVELOPMENT = ['pilot', 'reset_dev', 'mean_dev', 'memory_dev']
DRAWS = 20000
SEEDS = [13, 79, 277, 643, 1051]


def read(name):
    return json.loads((ROOT / f'{name}.json').read_text())


def choose():
    scores = {}
    for name in DEVELOPMENT:
        case = read(name)
        assert not case['settings']['final']
        rows = [entry for arm in case['models'].values() for entry in arm.values()]
        assert len(rows) == 4
        scores[name] = [sum(r['joint'] for r in rows),
                        float(np.mean([r['certainty_equivalent'] for r in rows])),
                        -float(np.mean([r['nll'] for r in rows]))]
    return scores, max(scores, key=scores.get)


def bootstrap(cost, weights):
    """Each replicate resamples packets once for all seeds and all models."""
    return -.5*np.log(weights @ cost.T).mean(1)


def summarize(entries, truth, weights):
    pred = np.array([e['predictions'] for e in entries])
    rev = np.array([e['reverse_predictions'] for e in entries])
    correct = pred == truth
    exact = correct.all(2)
    costs = np.exp(-correct.mean(2) - exact)
    ces = -.5*np.log(costs.mean(1))
    np.testing.assert_allclose(ces, [e['certainty_equivalent'] for e in entries], atol=1e-12)
    np.testing.assert_array_equal(exact.sum(1), [e['joint'] for e in entries])
    np.testing.assert_array_equal(correct.sum((1, 2)), [e['correct'] for e in entries])
    stats = dict(joints=exact.sum(1).tolist(), slots=correct.sum((1, 2)).tolist(),
                 mean_joint=float(exact.sum(1).mean()),
                 mean_score=float(ces.mean()), scores=ces.tolist(),
                 reversed_joint=(rev == truth).all(2).sum(1).tolist(),
                 changed_by_reversal=(rev != pred).sum((1, 2)).tolist())
    if 'train_s' in entries[0]:
        stats.update(mean_nll=float(np.mean([e['nll'] for e in entries])),
                     parameters=entries[0]['parameters'],
                     median_train_s=float(np.median([e['train_s'] for e in entries])))
    return stats, ces, bootstrap(costs, weights)


def build():
    scores, chosen = choose()
    # Optional split into multiple single-process jobs.
    sources = [read(name) for name in ['primary', 'controls', 'longer']]
    truth = np.array(sources[0]['truth'])
    n = len(truth)
    assert truth.shape == (92, 4)
    arms = {f'svc_{k}': [v] for k, v in sources[0]['baseline'].items()}
    for i, case in enumerate(sources):
        assert case['settings']['final'] and case['settings']['seeds'] == SEEDS
        assert case['settings']['steps'] == (270 if i == 2 else 180)
        for k in ['read', 'separate']:
            assert case['settings'][k] == read(chosen)['settings'][k]
        assert case['truth'] == truth.tolist()
        assert case['split'] == sources[0]['split'] and case['source'] == sources[0]['source']
        for k, entries in case['models'].items():
            name = k if i != 2 else f'{k}_long'
            assert name not in arms
            arms[name] = [entries[str(s)] for s in SEEDS]
    assert set(arms) == {'ordinary', 'hepta', 'steep', 'endpoint', 'hit_only', 'ordinary_long',
                         'svc_mean', 'svc_ordered', 'svc_last'}
    weights = np.random.default_rng(77891).multinomial(n, np.full(n, 1/n), size=DRAWS)/n
    stats = {k: summarize(entries, truth, weights) for k, entries in arms.items()}
    contrasts = {}
    for key, (row, ce, boot) in stats.items():
        if key == 'hepta':
            continue
        diff = stats['hepta'][1] - ce
        ci = np.quantile(stats['hepta'][2] - boot, [.025, .975])
        contrasts[key] = dict(mean=float(diff.mean()), individual=diff.tolist(),
                              interval=ci.tolist(), positive=int((diff > 0).sum()))
    return dict(dev=scores, selected=chosen, packets=n, bootstrap=DRAWS,
                models={k: v[0] for k, v in stats.items()}, hepta_minus=contrasts)


if __name__ == '__main__':
    result = build()
    (ROOT/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
    for k, row in result['models'].items():
        delta = result['hepta_minus'].get(k)
        print(k, row['joints'], round(row['mean_score'], 5), '' if delta is None else
              np.round([delta['mean'], *delta['interval']], 5))
