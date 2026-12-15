"""Read-only audit of the archived rows. No scientific Python packages required."""
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / (name+'.json')).read_text())


def check(row, truth):
    assert len(row['predictions']) == len(truth)
    assert all(len(a) == 4 and all(0 <= i < 9 for i in a) for a in row['predictions'])
    counts = [sum(i == j for i, j in zip(a, b)) for a, b in zip(row['predictions'], truth)]
    z = sum(math.exp(-k/4 - (k == 4)) for k in counts)/len(counts)
    assert sum(counts) == row['correct']
    assert counts.count(4) == row['joint']
    assert math.isclose(-.5*math.log(z), row['certainty_equivalent'], abs_tol=1e-12)
    return counts.count(4)


def verify():
    primary, summary = read('primary'), read('summary')
    truth = primary['truth']
    assert len(truth) == 92
    grouped = primary['split']['packets']
    assert sorted(sum(grouped, [])+primary['split']['dropped']) == list(range(370))
    assert sorted(primary['split']['fit']) == list(range(270))
    scores = {}
    for key in ['pilot', 'reset_dev', 'mean_dev', 'memory_dev']:
        obj = read(key)
        fit = set(obj['split']['fit'])
        packets = sum(obj['split']['packets'], [])+obj['split']['dropped']
        assert len(fit) == 180 and len(set(packets)) == 90 and not fit.intersection(packets)
        scores[key] = sum(check(row, obj['truth']) for rows in obj['models'].values()
                          for row in rows.values())
    assert max(scores, key=scores.get) == summary['selected']
    assert scores == {k: v[0] for k, v in summary['dev'].items()}
    for name in ['primary', 'controls', 'longer']:
        obj = read(name)
        assert obj['truth'] == truth
        assert obj['source'] == primary['source'] and obj['split'] == primary['split']
        assert obj['settings']['steps'] == (270 if name == 'longer' else 180)
        assert obj['settings']['seeds'] == [13, 79, 277, 643, 1051]
        for k, row in obj['baseline'].items():
            assert check(row, truth) == summary['models']['svc_'+k]['joints'][0]
        for k, rows in obj['models'].items():
            label = k if name != 'longer' else 'ordinary_long'
            assert [check(rows[str(seed)], truth) for seed in obj['settings']['seeds']] == (
                summary['models'][label]['joints'])
            assert all(row['parameters'] == 5481 for row in rows.values())
    renewal = read('renewal')
    exact, bridge = renewal['exact'], renewal['bridge']
    assert max(abs(a[0]-b[0]) for a, b in zip(exact, bridge)) < renewal['hoeffding_bound']
    assert exact[1][0]-renewal['collapsed'][1][0] > .09
    projected = read('projection')
    for key, values in projected['projected'].items():
        errors = [abs(u-v) for u, v in zip(sum(values['event_probabilities'], []),
                                            sum(projected['bridge'], []))]
        assert len(errors) == 240 and math.isclose(sum(errors)/len(errors), values['mae'])
    assert projected['constant']['64']['maximum_error'] < .00026
    assert projected['constant']['64']['maximum_bound'] < .0362
    frozen = read('frozen')
    assert set(frozen) == set(primary['models']['hepta'])
    for seed, rows in frozen.items():
        original = primary['models']['hepta'][seed]['predictions']
        assert rows['0']['predictions'] == original
        assert set(rows) == {'0', '1', '8', '16', 'swap'}
        for k, row in rows.items():
            check(row, truth)
            assert sum(i != j for i, j in zip(sum(row['predictions'], []), sum(original, []))) == row['changed']
    interventions = {}
    for k in ('0', '1', '8', '16', 'swap'):
        cases = [v[k] for v in frozen.values()]
        interventions[k] = dict(joint=[v['joint'] for v in cases],
                                changed=sum(v['changed'] for v in cases),
                                score=sum(v['certainty_equivalent'] for v in cases)/len(cases),
                                nll=sum(v['nll'] for v in cases)/len(cases))
    return {'packets': len(truth), 'dev': scores, 'frozen_replays': len(frozen),
            'interventions': interventions,
            'constant_two_tick_error': exact[1][0]-renewal['collapsed'][1][0]}


if __name__ == '__main__':
    print(json.dumps(verify(), sort_keys=True))
