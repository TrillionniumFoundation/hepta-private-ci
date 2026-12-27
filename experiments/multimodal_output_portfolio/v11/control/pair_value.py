"""Two-request V10 costs. Empirical signed value of a *learned* future rule."""
from quartet import (np, A, B, IND, MAC, BASE, WIDTH, start, finish, g, ETA, ridge_predict)
from control import emit_all, inputs
from fit import PENALTIES, BLENDS, inside, balanced

LIMIT = 160000
START = 2 * 54 * 32 + 32 * sum(WIDTH) + 178 * 16
INCREMENT = MAC - BASE
COST = START + INCREMENT
assert START == 59552
np.testing.assert_array_equal(INCREMENT, (A > 0) * (54 * 32 + 56 * 5) +
                              32 * (np.array([0, *WIDTH])[A] + np.array([0, *WIDTH])[B]))
ROUTES = np.indices((len(A), len(A))).reshape(2, -1).T
ROUTES = ROUTES[COST[ROUTES].sum(1) <= LIMIT]
PRICES, BUCKET = np.unique(COST[ROUTES].sum(1), return_inverse=True)
GROUPS, GROUP = np.unique(np.c_[BUCKET, A[ROUTES]], axis=0, return_inverse=True)
BUCKET = BUCKET.ravel()
GROUP = GROUP.ravel()
COUNTS = np.bincount(GROUP)
MENUS = np.array([np.resize(np.flatnonzero(GROUP == k), 2) for k in range(len(GROUPS))])
RECOURSE = np.flatnonzero(COUNTS == 2)
AVAILABLE = [np.flatnonzero(GROUPS[:, 0] == b) for b in range(len(PRICES))]
EXPOSED = np.array([len(m) > 1 and np.any(COUNTS[m] > 1) for m in AVAILABLE])
assert max(COUNTS) == 2
assert (len(ROUTES), len(PRICES), len(GROUPS), len(RECOURSE), EXPOSED.sum()) == (167, 39, 116, 51, 16)
BINS = 8
# 32 event states, 54 standardized drives, 24 side features, 68 prefix statistics.
MIDDLE = np.r_[0:32, 64:142, 142:167, 192:217, 167:185]
# 32 event states, 12 side features, 12 motion and audio statistics.
LATE = np.r_[0:32, 118:130, 142:150, 152:156]
assert len(set(MIDDLE)) == 178 and len(set(LATE)) == 56


def all_paths(p, prep, row):
    _, x, y = g.packet(row)
    z = inputs(prep, x)
    h = g.roll(p, "event", z)
    loss = emit_all(p, prep, z, h, y, True)[-1]
    return np.exp(ETA * loss), y


def sample(p, prep, row):
    ids, words, _, audio, video = row
    x, h, adapt, _, draft = start(p, prep, words, audio[:, :12], video[:, :3])
    z, _, _ = finish(p, prep, words, audio[:, :20], video[:, :5], h, adapt, draft)
    moments, _ = all_paths(p, prep, row)
    delta = np.zeros((len(ids), 4, 5))
    delta[:, A[1:] - 1, B[1:]] = moments[:, IND[A[1:], 0]] - moments[:, 1:]
    return ids, x[:, MIDDLE], z[:, LATE], moments[:, :1] - moments, delta.reshape(len(ids), 20)


def factors(x, y, ids):
    w = balanced(ids)
    mu = w @ x
    sd = np.maximum(np.sqrt(w @ ((x - mu) ** 2)), 1.e-8)
    z = np.clip((x - mu) / sd, -6., 6.)
    offset = w @ z
    t = z - offset
    base = w @ y
    gram = (t.T * w) @ t
    rhs = (t.T * w) @ (y - base)
    vals, vectors = np.linalg.eigh(gram)
    return mu, sd, vals, vectors, vectors.T @ rhs, offset, base


def solve(system, lam):
    mu, sd, vals, vectors, rhs, offset, base = system
    w = vectors @ (rhs / (lam + vals[:, None]))
    return dict(mu=mu, sd=sd, w=w, b=base - offset @ w)


def select(train, dev, late):
    def data(row):
        ids, x, z, y, t = row
        return (z, t, ids) if late else (x, y[:, 1:], ids)

    x, y, ids = data(train)
    u, v, people = data(dev)
    fact = factors(x, y, ids)
    err = [balanced(people) @ ((ridge_predict(u, solve(fact, lam)) - v) ** 2) for lam in PENALTIES]
    selected = PENALTIES[np.argmin(err, axis=0)]
    model = solve(fact, selected)
    oof = np.zeros_like(y)
    for fold in range(6):
        keep = ids % 6 != fold
        sub = solve(factors(x[keep], y[keep], ids[keep]), selected)
        oof[~keep] = ridge_predict(x[~keep], sub)
    return model, oof, ridge_predict(u, model), selected.tolist()


def pair_data(row, middle, late):
    ids, _, _, y, _ = row
    idx = inside(ids, 2)
    # Both row orders make the correction equivariant under swaps of paired requests.
    pairs = np.vstack([idx, idx[:, ::-1]])
    w = balanced(ids[pairs[:, 0]])
    early = np.c_[np.zeros(len(y)), middle]
    future = np.zeros_like(early)
    future[:, 1:] = late.reshape(len(y), 4, 5)[:, A[1:] - 1, B[1:]]
    return early[pairs], future[pairs], y[pairs], w


def sums(scores):
    return scores[:, 0, ROUTES[:, 0]] + scores[:, 1, ROUTES[:, 1]]


def calibrator(early, late, truth, weights):
    """Estimate E[realized change | menu, bin(abs(predicted margin))]."""
    x, z, y = map(sums, (early, late, truth))
    cuts = np.zeros((len(GROUPS), BINS - 1))
    correction = np.zeros((len(GROUPS), BINS))
    for k in RECOURSE:
        i, j = MENUS[k]
        margin = x[:, i] - x[:, j]
        reward = ((z[:, i] >= z[:, j]).astype(float) - (margin >= 0)) * (y[:, i] - y[:, j])
        cuts[k] = np.quantile(abs(margin), np.arange(1, BINS) / BINS)
        bins = np.searchsorted(cuts[k], abs(margin), side="right")
        base = weights @ reward
        # One pooled pseudo-bin scales back noisy tail estimates.
        mass = np.bincount(bins, weights=weights, minlength=BINS)
        numerator = np.bincount(bins, weights=weights * reward, minlength=BINS)
        correction[k] = (numerator + base / BINS) / (mass + 1. / BINS)
    return dict(cuts=cuts, correction=correction)


def first(early, table, blends):
    """A's optimum locks the available payment. Every candidate is priced at that level."""
    value = sums(early)
    base = value.argmax(1)
    bucket = BUCKET[base]
    out = np.repeat(GROUP[base, None], len(blends), axis=1)
    for b in np.unique(bucket):
        valid = np.flatnonzero(bucket == b)
        menus = AVAILABLE[b]
        if len(menus) == 1:
            continue
        scores = value[valid][:, MENUS[menus]]
        margin = abs(scores[:, :, 0] - scores[:, :, 1])
        bins = (margin[:, :, None] >= table["cuts"][menus]).sum(2)
        gain = table["correction"][menus, bins]
        current = scores.max(2)
        for j, blend in enumerate(blends):
            candidate = current + blend * gain
            chosen = candidate.argmax(1)
            original = np.searchsorted(menus, GROUP[base[valid]])
            r = np.arange(len(valid))
            change = candidate[r, chosen] > candidate[r, original] + 1.e-14
            out[valid[change], j] = menus[chosen[change]]
    return base, out


def late_choices(groups, predicted):
    rows = np.arange(len(groups))[:, None]
    candidates = MENUS[groups]
    choices = B[ROUTES[candidates]]
    score = predicted[rows, 0, choices[:, :, 0]] + predicted[rows, 1, choices[:, :, 1]]
    return candidates[rows[:, 0], score.argmax(1)]


def fit(p, prep, train, dev):
    if min(train[0]) < 0 or max(train[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("fit/dev actors")
    training, held = sample(p, prep, train), sample(p, prep, dev)
    m, x, u, lm = select(training, held, False)
    l, z, v, ll = select(training, held, True)
    table = calibrator(*pair_data(training, x, z))
    early, future, truth, w = pair_data(held, u, v)
    _, options = first(early, table, BLENDS)
    later, actual = sums(future), sums(truth)
    rows = np.arange(len(w))
    dev_values = []
    for groups in options.T:
        cand = MENUS[groups]
        selected = cand[rows, later[rows[:, None], cand].argmax(1)]
        dev_values.append(float(-.5 * (w @ actual[rows, selected])))
    policy = dict(mid=m, late=l, table=table, blend=1.)
    return policy, dict(dev=dev_values, mid=lm, late=ll)


def deliver(p, prep, policy, arm, words, audio, video):
    n = len(words)
    if n % 2 or arm not in ("A", "B", "C", "U"):
        raise ValueError("expected whole pairs, arm A/B/C/U")
    if audio.shape != (n, 20, 40) or video.shape != (n, 5, 10, 10):
        raise ValueError("prefixes only")
    x, h, adapt, im, draft = start(p, prep, words, audio[:, :12], video[:, :3])
    scores = ridge_predict(x[:, MIDDLE], policy["mid"])
    mac = np.full(n, 2 * 54 * 32 + 32 * sum(WIDTH) + policy["mid"]["w"].size, int)
    assert np.all(mac == START)
    base, options = first(np.c_[np.zeros(n), scores].reshape(-1, 2, 17),
                          policy["table"], [policy["blend"], 1.])
    group = (options[:, 0] if arm == "C" else
             options[:, 1] if arm == "U" else GROUP[base])
    action = GROUPS[group, 1:].ravel()
    active = np.flatnonzero(action)
    out = [v.copy() for v in draft]

    def update(actions, hidden, image):
        for j, width in enumerate(WIDTH):
            local = actions[active] == j + 1
            if local.any():
                rows = active[local]
                out[j][rows] = g.raw(p, prep, hidden[local], image[local], j)
                mac[rows] += 32 * width

    pred = np.zeros((n, 5))
    joint = policy.get("joint_rule")
    after = MENUS[group, 0].copy()
    if len(active):
        update(action, h[active], im[active])
        z, hh, picture = finish(p, prep, np.asarray(words)[active], audio[active], video[active],
                                h[active], adapt[active], [f[active] for f in draft])
        mac[active] += 54 * 32
        if joint is not None:
            after = joint(policy, scores, group, action, active, x, z, mac)
        else:
            late = policy["late"]
            for a in range(1, 5):
                local = action[active] == a
                if not local.any():
                    continue
                cols = slice((a - 1) * 5, a * 5)
                model = dict(late, w=late["w"][:, cols], b=late["b"][cols])
                pred[active[local]] = ridge_predict(z[local][:, LATE], model)
                mac[active[local]] += model["w"].size
            after = late_choices(group, pred.reshape(-1, 2, 5))
    chosen = base if arm == "A" else after
    plans = ROUTES[chosen].ravel()
    assert np.array_equal(A[plans], action)
    if len(active):
        update(B[plans], hh, picture)
    for j in range(1, 4):
        out[j] = np.rint(out[j].clip(0., 1.) * 255.) / 255.
    assert np.array_equal(COST[plans], mac)
    assert np.array_equal(mac.reshape(-1, 2).sum(1), PRICES[BUCKET[base]])
    assert np.all(mac.reshape(-1, 2).sum(1) <= LIMIT)
    return out, chosen, mac

