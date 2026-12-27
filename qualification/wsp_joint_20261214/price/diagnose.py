"""Exploratory post-selection calibration diagnostics. The outputs do not revise the locked grid."""
from run import Archive, Path, Pairs, dump, np, scalar, score, softmax, sys


def comparisons(z, y, slot):
    ok = y >= 0
    y, z, slot = y[ok], z[ok], slot[ok]
    i, j = np.triu_indices(len(y), 1)
    keep = y[i] != y[j]
    i, j = i[keep], j[keep]
    lag = slot[j] - slot[i]
    m = (z[i, y[i]] - z[i, y[j]]) - (z[j, y[i]] - z[j, y[j]])
    for key, where in [("all", lag > 0), ("same_hour", slot[i]//4 == slot[j]//4),
                       ("same_quarter", slot[i]%4 == slot[j]%4), ("far", lag >= 16)]:
        h = m[where]
        yield dict(filter=key, pairs=len(h), mean_margin=h.mean(),
                   order=np.mean((h > 0) + .5*(h == 0)),
                   gap=np.mean(np.logaddexp(0, -h)) - np.log(2.))


def rotations(a, z, y, seed):
    """Circular shifts on the observed ordered labels. Descriptive null, not an exchangeability claim."""
    nulls = []
    for d in np.unique(a.day):
        ok = (a.day == d) & (y >= 0)
        values = []
        for k in range(int(ok.sum())):
            obs = Pairs(a.day[ok], np.roll(y[ok], k))
            values.append(obs.loss(z[ok]) - np.log(2.))
        nulls.append(np.array(values))
    rng = np.random.default_rng(seed)
    dist = np.mean([rng.choice(row, size=50000) for row in nulls[3:]], axis=0)
    actual = np.mean([row[0] for row in nulls[3:]])
    return dict(gap=actual, null025=np.quantile(dist, .025), null975=np.quantile(dist, .975),
                tail=(1 + int((dist <= actual).sum())) / (len(dist) + 1))


def study(a, ids, target):
    sp = a.z0
    train = (a.day < a.days[2]) & (a.y >= 0)
    prior = np.log(np.bincount(a.y[train], minlength=7) + .5)
    baseline = np.tile(prior, (len(sp), 1))
    def anchored(tau):
        # A post-hoc external diagonal affine calibration, distinct from the v8 mixture.
        return prior + tau * (sp - sp[train].mean(0))

    arms = dict(raw=sp, v8=np.log(a.beta + a.alpha*softmax(sp, axis=1)),
                constant=baseline, anchored_alpha=anchored(a.alpha), anchored_025=anchored(.25))
    daily = []
    for d in a.days:
        obs = a.day == d
        for name, z in arms.items():
            for metric in comparisons(z[obs], a.y[obs], ids[obs]):
                daily.append(dict(date=str(np.datetime64(int(d), "D")), arm=name, **metric))
    dump(target/"diagnostic_days.csv", daily)
    checks = []
    for name, z in arms.items():
        for phase, obs in [("fit", a.day < a.days[2]), ("validation", a.day == a.days[2]),
                            ("test", a.day > a.days[2])]:
            m = score(a, z, obs)
            checks.append(dict(arm=name, phase=phase,
                               **{k: m[k] for k in ["pair", "above_flat", "raw_nll", "raw_brier",
                                                      "raw_hits", "correct_order"]}))
    dump(target/"diagnostic_scores.csv", checks)
    rot = [dict(arm=name, **rotations(a, z, a.y, 18125)) for name, z in arms.items() if name != "constant"]
    dump(target/"diagnostic_rotation.csv", rot)
    tracks = []
    for i in range(3, len(a.days)):
        obs = a.day == a.days[i]
        pairs = Pairs(a.day[obs], a.y[obs])
        for k in [1, 2, 3, 9]:
            train_days = (a.day >= a.days[max(0, i-k)]) & (a.day < a.days[i])
            dev = Pairs(a.day[train_days], a.y[train_days])
            tau = scalar(dev, sp[train_days])
            tracks.append(dict(date=str(np.datetime64(int(a.days[i]), "D")), lookback=k, tau=tau,
                               gap=pairs.loss(tau * sp[obs]) - np.log(2.)))
    dump(target/"diagnostic_rolling.csv", tracks)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    a = Archive(folder)
    with np.load(folder/"market.npz", allow_pickle=False) as m:
        study(a, m["ids"], Path(sys.argv[2]))
