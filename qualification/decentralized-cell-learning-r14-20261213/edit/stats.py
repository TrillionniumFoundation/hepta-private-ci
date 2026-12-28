"""Descriptive paired statistics for the fixed historical simulation."""
from model import np, y, d, BASE
import hashlib


def summarize(trace, logs, modes):
    assert logs.shape == (8*20*12*3, 9)
    assert len(set(map(tuple, logs[:, :4]))) == len(logs)
    base = trace[:, modes.index('anchor'), :11]
    size = np.bincount(d.owner)
    pick = np.random.default_rng(476).integers(len(size), size=(10_000, len(size)))
    den = size[pick].sum(1)
    out = {}
    for k, name in enumerate(modes):
        pred = trace[:, k]
        p = pred[:, :11]
        assert np.array_equal(p[:, 0], p[:, 10])
        good = p == y
        main = good.mean(axis=(1, 2))
        paired = good.mean(axis=(0, 1)) - (base == y).mean(axis=(0, 1))
        by_owner = np.bincount(d.owner, weights=paired)
        ci = np.quantile(by_owner[pick].sum(1)/den, [.025, .975])
        initial = good[:, :1]
        table = logs[logs[:, 3] == k]
        times = {}
        for phase, steps in [('all', range(11)), ('initial', [0]), ('add', range(1, 6)),
                             ('remove', range(6, 11)), ('founder', [11])]:
            costs = table[np.isin(table[:, 2], steps)]
            totals = np.array([costs[costs[:, 0] == j, 4:].sum(0) for j in range(len(trace))])
            assert len(set(totals[:, 0])) == 1
            times[phase] = [int(totals[0, 0]), *np.median(totals[:, 1:]/1e9, axis=0).tolist()]
        score = dict(
            sha256=hashlib.sha256(pred.tobytes()).hexdigest(),
            successful_per_seed=good.sum((1, 2)).tolist(),
            correct_nonwait_per_seed=(good & (y != 0)).sum((1, 2)).tolist(),
            false_call_per_seed=((p > 0) & (y == 0)).sum((1, 2)).tolist(),
            accuracy=float(main.mean()),
            vs_anchor=[float(paired.mean()), *ci.tolist()],
            by_version=(pred == y).mean(axis=(0, 2)).tolist(),
            by_source=[float(good[:, :, d.source == source].mean()) for source in range(4)],
            fold_zero=float(good[:, :, d.fold == 0].mean()),
            lost_at_all_joins=(initial[:, 0] & ~good[:, 5]).sum(1).tolist(),
            gained_at_all_joins=(~initial[:, 0] & good[:, 5]).sum(1).tolist(),
            displaced_at_all_joins=(p[:, 0] != p[:, 5]).sum(1).tolist(),
            success_at_founder_exit=(pred[:, 11] == y).sum(1).tolist(),
            wall_per_seed=[int(table[(table[:, 0] == j) & (table[:, 2] < 11), 7].sum())/1e9
                           for j in range(len(trace))],
            timings=times,
        )
        out[name] = score
        print(name, score['accuracy'], score['success_at_founder_exit'], times['all'], flush=True)
    return out
