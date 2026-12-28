"""Summarize held-out predictions, keeping the account as the sampling unit."""
import hashlib
import json
from route import D, N, active, np, reward, run, teachers
from train import acc, multi, t
from fallback import verify


def scores(y):
    return np.column_stack([y[:, 0], y[:, 0] * active, y[:, 0] * multi,
                            y[:, 1] * ~active, y[:, 2], y[:, 4] >= 0,
                            reward(y, y[:, 4] >= 0) / 64])


def mean_score(rows):
    return np.mean([scores(x) for x in rows], axis=0)


def hindsight(rows):
    out = np.zeros_like(rows[0])
    for src in teachers:
        ids = t == src
        out[ids] = max((a[ids] for a in rows), key=lambda z: reward(z, z[:, 4] >= 0).sum())
    return out


def paired(a, b):
    # Ratio-of-totals bootstrap, pairing operating points on complete accounts.
    ids = np.arange(acc.max() + 1)
    pick = np.random.default_rng(61707).choice(ids, size=(10000, len(ids)))
    count = np.bincount(acc)[pick].sum(1)
    out = []
    for delta in (a - b).T[[0, -1]]:
        draws = np.bincount(acc, weights=delta)[pick].sum(1) / count
        out.append(np.round(100 * np.r_[delta.mean(), np.quantile(draws, [.025, .975])], 4).tolist())
    return out


def summary(obs):
    main = obs['7']
    rows = {key: scores(val) for key, val in obs.items()}
    rows["best_gate"] = scores(hindsight([obs[k] for k in "124"]))
    rows["one_mean"] = mean_score([obs[k] for k in "124"])
    rows["two_mean"] = mean_score([obs[k] for k in "356"])
    rows["shuffle"] = mean_score([obs[f'r{k}'] for k in range(12)])
    rows["best_copy"] = scores(hindsight([obs[f'copy{k}'] for k in range(3)]))
    rows["best_hybrid"] = scores(hindsight([obs[f'hybrid{k}'] for k in "124"]))
    with np.load(D / 'routes.npz', allow_pickle=False) as archive:
        for k in ('single', 'post_net', 'post_hit', 'pooled', 'equal'):
            y = archive[k].copy()
            count = 3 if k == 'equal' else 1
            y[:, 4] = 0
            rows[k] = scores(y)
            rows[k][:, 5] = count
            rows[k][:, -1] -= (count - 1)/64
    with np.load(D / 'corrected.npz', allow_pickle=False) as archive:
        y = np.column_stack([archive['1.0'], np.zeros(N, int)])
        rows['corrected'] = scores(y)
        rows['corrected'][:, 5] = 3
        rows['corrected'][:, -1] -= 2/64
    assert rows['corrected'][:,0].sum() == 7976
    planned = ['best_gate', 'shuffle', 'pool', 'single', 'post_net', 'pooled', 'equal', 'corrected']
    planned.extend(['best_copy', 'local', 'hybrid7', 'best_hybrid'])
    return dict(
        hia=verify(),
        hybrid={k: paired(rows['hybrid7'], rows[k]) for k in ['local', 'best_hybrid', 'best_gate']},
        totals={k: np.round(a.sum(0), 4).tolist() for k, a in rows.items()},
        paired={k: paired(rows['7'], rows[k]) for k in planned},
        by_teacher={s: {k: np.round(rows[k][t == s].sum(0), 4).tolist()
                         for k in ['7', *planned]} for s in teachers},
        edges={s: np.bincount(main[t == s, 4] + 1, minlength=7).tolist() for s in teachers},
        digest={k: hashlib.sha256(y.astype("<i4").tobytes()).hexdigest() for k, y in obs.items()})


if __name__ == '__main__':
    print(json.dumps(summary(run()), ensure_ascii=False, sort_keys=True, separators=(',', ':')))
