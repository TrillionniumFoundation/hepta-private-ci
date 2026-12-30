"""Commit one panel's nine actions before joining a separately supplied outcome."""
import sys, json, hashlib
from pathlib import Path
from replay import (Panel, SAMPLE, PIN, OUT, sha, save_json, save_csv, calibration, scenarios,
                    np, ACTIONS)
import audit


def canonical(panel):
    digest = hashlib.sha256()
    for name in ('t', 'ix', 'cost', 'z', 'V', 'M'):
        arr = np.ascontiguousarray(getattr(panel, name))
        descriptor = json.dumps([name, arr.dtype.str, list(arr.shape)]).encode()
        digest.update(descriptor)
        digest.update(arr.tobytes())
    return digest.hexdigest()


def prediction(data, key, base, policies):
    # No access to labels or payoffs. Dummy unknowns only instantiate the
    # panel checks. Decision code sees no settlements.
    t = data[key + '_t'].astype(np.int64)
    idx = data[key + '_ix'].astype(np.int64)
    panel = Panel(key, t, idx, data[key + '_z'].astype(float), data[key + '_cost'].astype(float),
                  np.full((len(t), 3, 2), np.nan), base['V'].astype(float), base['M'].astype(float))
    values = []
    for policy in policies:
        path = panel.direct(*calibration(base, policy['regime']), np.asarray(policy['delta']))
        values.append(dict(regime=policy['regime'], family=policy['family'], code=path.tolist()))
    record = dict(source=sha(__file__), sample=PIN, seal=sha(OUT / 'sealed.json'),
                  feature_digest=canonical(panel), panel=key, slots=len(t), observed=len(idx),
                  paths=values)
    return panel, record


def run(mode, key, features, outcome=None):
    assert key in ('B', 'C', 'F')
    records = audit.load()
    target = OUT / ('fresh_' + key + '_actions.json')
    with np.load(SAMPLE, allow_pickle=False) as base, np.load(features, allow_pickle=False) as data:
        panel, record = prediction(data, key, base, records)
        if mode == 'freeze':
            assert outcome is None
            if not target.exists():
                save_json(target, record)
            if json.loads(target.read_text()) != record:
                raise ValueError('changed feature source, code or sealed actions')
            print('committed', key, sha(target), flush=True)
            return
        if mode != 'audit' or outcome is None:
            raise ValueError('usage: fresh.py freeze PANEL features.npz or audit PANEL features.npz outcome.npz')
        assert json.loads(target.read_text()) == record
        with np.load(outcome, allow_pickle=False) as pay:
            panel.pay = pay[key + '_pay'].astype(float)
            for name in ('t', 'ix', 'cost', 'z'):
                if key + '_' + name in pay.files:
                    assert np.array_equal(getattr(panel, name), pay[key + '_' + name])
        panel.__post_init__()
        for saved, choice in zip(record['paths'], records, strict=True):
            assert np.array_equal(saved['code'],
                panel.direct(*calibration(base, choice['regime']), np.asarray(choice['delta'])))
        rows = list(scenarios(panel, base, records))
        save_csv(OUT / f'fresh_{key}_scenarios.csv', rows)
        save_csv(OUT / f'fresh_{key}_summary.csv', audit.summary(rows, key, key))
        save_json(OUT / f'fresh_{key}_audit.json', dict(panel=key, seal=sha(OUT / 'sealed.json'),
                  actions=sha(target), label_source=sha(outcome), feature_digest=record['feature_digest'],
                  result=sha(OUT / f'fresh_{key}_scenarios.csv')))
        print('audited', key, sha(target), sha(outcome), flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
