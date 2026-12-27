"""Actor-demeaned contrasts and cross-fitted values of the learned continuation."""
from itertools import combinations
from quartet import (np, ETA, PATHS, PAIRS, start, finish, ridge_predict, edge_features,
                     middle_values, allocate, g, linear_mac, CAP)
from control import inputs, emit_all
from train import balanced

PENALTIES = np.array([.003, .03, .3, 3., 30., 300.])
BLENDS = np.array([0., .25, .5, .75, 1.])


def center(x, ids):
    # Columnwise, per actor. This equals fitting all pairwise contrasts with
    # 1/n^2 weighting per pair, since sum_{i<j}(e_i-e_j)^2 = n sum_i(e_i-e_bar)^2.
    out = x.copy()
    for key in np.unique(ids):
        rows = ids == key
        out[rows] -= x[rows].mean(0)
    return out


def design(x, y, ids):
    weights = balanced(ids)
    mu = weights @ x
    sd = np.maximum(np.sqrt(weights @ ((x - mu) ** 2)), 1.e-8)
    z = center(np.clip((x - mu) / sd, -6., 6.), ids)
    t = center(y, ids)
    gram = (z.T * weights) @ z
    rhs = (z.T * weights) @ t
    vals, vectors = np.linalg.eigh(gram)
    return mu, sd, vals, vectors, vectors.T @ rhs


def solve(factors, penalty):
    mu, sd, vals, vectors, rhs = factors
    coef = vectors @ (rhs / (vals[:, None] + penalty))
    # Within-actor ranking is insensitive to the intercept for each contrast.
    return dict(mu=mu, sd=sd, w=coef, b=np.zeros(coef.shape[1]))


def choose(x, y, ids, u, t, dev_ids):
    factors = design(x, y, ids)
    err = []
    for lam in PENALTIES:
        gap = center(ridge_predict(u, solve(factors, lam)) - t, dev_ids)
        err.append(balanced(dev_ids) @ (gap * gap))
    lam = PENALTIES[np.argmin(err, axis=0)]
    return solve(factors, lam), lam


def all_moments(p, prep, row):
    """Used outside deployment for fitting, calibration, or post-hoc scoring only."""
    _, x, y = g.packet(row)
    z = inputs(prep, x)
    hs = g.roll(p, "event", z)
    loss = emit_all(p, prep, z, hs, y, True)[-1][:, PATHS]
    return np.exp(ETA * loss), y


def contrasts(m):
    d = m[:, ::2] - m[:, 1::2]
    c = .5 * (m[:, ::2] + m[:, 1::2])
    return np.column_stack([d, c[:, 0] - c[:, 1]])


def packet(p, prep, row):
    ids, words, _, audio, video = row
    mid, h, adapt, _, draft = start(p, prep, words, audio[:, :12], video[:, :3])
    late, _, _ = finish(p, prep, words, audio[:, :20], video[:, :5], h, adapt, draft)
    moments, _ = all_moments(p, prep, row)
    return ids, mid, late, moments


def inside(ids, size):
    return np.vstack([list(combinations(np.flatnonzero(ids == actor), size))
                      for actor in np.unique(ids)])


def edges(ids, x, mid, late, y):
    rows = inside(ids, 2)
    i, j = rows.T
    feats = edge_features(x[i], x[j], mid[i], mid[j])
    # Identical scores are resolved by row index, consistently with allocate().
    premium = .5 * np.where(late[i] >= late[j], 1., -1.) * (y[i, :2] - y[j, :2])
    return feats, premium, ids[i]


def assess_blends(dev, early, late, option):
    ids, mid, _, m = dev
    quartets = inside(ids, 4)
    weights = balanced(ids[quartets[:, 0]])
    # Evaluate each edge only once in this complete dev enumeration.
    pairs = inside(ids, 2)
    i, j = pairs.T
    z = edge_features(mid[i], mid[j], early[i], early[j])
    table = np.full((len(ids), len(ids), 2), np.nan)
    table[i, j] = ridge_predict(z, option)
    left, right = quartets[:, PAIRS].transpose(2, 0, 1)
    edge = table[left, right]
    assert np.all(np.isfinite(edge))
    scores = []
    for blend in BLENDS:
        _, val = middle_values(early[quartets], edge, blend)
        chosen = allocate(val.argmin(1), late[quartets])
        scores.append(float(weights @ m[quartets, chosen].mean(1)))
    return scores


def fit(p, prep, train, dev):
    if min(train[0]) < 0 or max(train[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("fit or dev actor boundary violated")
    ids, x, z, m = packet(p, prep, train)
    held = packet(p, prep, dev)
    people, u, v, f = held
    y, t = contrasts(m), contrasts(f)
    mid, lm = choose(x, y, ids, u, t, people)
    late, ll = choose(z, y[:, :2], ids, v, t[:, :2], people)

    # Actor-disjoint nuisance predictions, conditional on dev-selected penalties.
    first = np.zeros_like(y)
    last = np.zeros_like(y[:, :2])
    for fold in range(6):
        test = ids % 6 == fold
        keep = ~test
        for data, target, lam, dest in ((x, y, lm, first), (z, y[:, :2], ll, last)):
            model = solve(design(data[keep], target[keep], ids[keep]), lam)
            dest[test] = ridge_predict(data[test], model)
    e = ridge_predict(u, mid)
    l = ridge_predict(v, late)
    option, lo = choose(*edges(ids, x, first, last, y), *edges(people, u, e, l, t))
    scores = assess_blends(held, e, l, option)
    policy = dict(mid=mid, late=late, option=option, blend=1.)
    assert linear_mac(policy) <= CAP
    return policy, dict(mid=lm.tolist(), late=ll.tolist(), option=lo.tolist(), dev=scores)


def calibrate(policies, stats):
    """Share a single mixture across all ten generators, using development only."""
    values = np.mean([stats[k]["dev"] for k in policies], axis=0)
    blend = float(BLENDS[np.argmin(values)])
    for policy in policies.values():
        policy["blend"] = blend
    return dict(grid=BLENDS.tolist(), moments=values.tolist(), selected=blend)

