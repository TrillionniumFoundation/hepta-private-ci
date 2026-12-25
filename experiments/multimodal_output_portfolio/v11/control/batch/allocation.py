"""Exact four-request commitment and matching of the learned continuation rule."""
import sys
from pathlib import Path
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quartet as q
import pair_value as p
from quartet import A, B, WIDTH, g, np, ridge_predict, ETA
from fit import BLENDS
from train import balanced

ALL = np.indices((17,) * 4).reshape(4, -1).T
ALL_COST = p.COST[ALL].sum(1)
FOUR_COSTS = np.unique(p.PRICES[:, None] + p.PRICES)
MASK = np.isin(ALL_COST, FOUR_COSTS)
PAIRS = np.indices((17, 17)).reshape(2, -1).T
PAIR_COST = p.COST[PAIRS].sum(1)
SORT = np.argsort(PAIR_COST, kind="stable")
HALF_COST, STARTS = np.unique(PAIR_COST[SORT], return_index=True)
assert len(ALL) == 83521 and MASK.sum() == 42027 and len(FOUR_COSTS) == 311
assert FOUR_COSTS.max() <= 320000


class Price:
    def __init__(self, cost):
        self.cost = int(cost)
        self.paths = ALL[ALL_COST == cost]
        self.first, self.id, sizes = np.unique(A[self.paths], axis=0, return_inverse=True,
                                               return_counts=True)
        self.id = self.id.ravel()
        self.order = np.argsort(self.id, kind="stable")
        self.sorted_id = self.id[self.order]
        self.starts = sizes.cumsum() - sizes
        self.members = np.full((len(sizes), max(sizes)), -1, int)
        for j, size in enumerate(sizes):
            self.members[j, :size] = self.order[self.starts[j]:self.starts[j]+size]
        left, right = np.where(HALF_COST[:, None] + HALF_COST == cost)
        self.left, self.right = left, right


MARKET = {int(s): Price(s) for s in FOUR_COSTS}
assert sum(len(k.first) for k in MARKET.values()) == 9105
assert max(k.members.shape[1] for k in MARKET.values()) == 24


def total(values, paths):
    """Total across four distinct requests, without a linear projection."""
    return sum(values[:, i, paths[:, i]] for i in range(4))


def anchor(scores):
    """Two separate exact pair commitments. Sets a feasible price for every arm."""
    winners = p.sums(scores.reshape(-1, 2, 17)).argmax(1)
    routes = p.ROUTES[winners].reshape(-1, 4)
    return routes, p.COST[routes].sum(1)


def convolution(values, costs, maximize=True):
    """Independent exact proof by joining two unrestricted two-request frontiers."""
    half = values.reshape(-1, 2, 17)
    table = half[:, 0, PAIRS[:, 0]] + half[:, 1, PAIRS[:, 1]]
    reduce = np.maximum if maximize else np.minimum
    opt = np.max if maximize else np.min
    frontier = reduce.reduceat(table[:, SORT], STARTS, axis=1).reshape(-1, 2, len(HALF_COST))
    result = np.empty(len(values))
    for cost in np.unique(costs):
        market = MARKET[int(cost)]
        ids = np.flatnonzero(costs == cost)
        pairs = frontier[ids, 0][:, market.left] + frontier[ids, 1][:, market.right]
        result[ids] = opt(pairs, axis=1)
    return result


def innovations(train, early, late):
    ids, _, _, _, realized = train
    actors = np.unique(ids)
    rng = np.random.default_rng(110412)
    rows = np.array([rng.choice(np.flatnonzero(ids == a), size=4, replace=False) for a in actors])
    early = np.c_[np.zeros(len(ids)), early]
    increment = early[:, 1:] - early[:, q.IND[A[1:], 0]]
    results = []
    for raw in (late, realized):
        delta = raw.reshape(len(ids), 4, 5)[:, A[1:] - 1, B[1:]] - increment
        data = np.c_[np.zeros(len(ids)), delta][rows]
        data -= data.mean(0)
        assert np.max(abs(data[:, :, B == 0])) < 1.e-12
        results.append(data)
    return tuple(results)


def continuation(price, current, shock, outcome):
    """For each first action score a future forecast winner using its realized innovation."""
    paths = price.paths[price.order]
    # n quartets x 48 scenarios x same-price routes, ordered by the first choice.
    base = current[:, None, price.order]
    signal = base + total(shock, paths)[None, :, :]
    best = np.maximum.reduceat(signal, price.starts, axis=2)
    hit = signal == best[:, :, price.sorted_id]
    indices = np.where(hit, np.arange(len(paths)), len(paths))
    chosen = np.minimum.reduceat(indices, price.starts, axis=2)
    truth = base + total(outcome, paths)[None, :, :]
    return np.take_along_axis(truth, chosen, axis=2).mean(1)


def plan(scores, shocks, blends):
    """Exact current and restricted two-stage optima at the same total price."""
    if scores.ndim != 3 or scores.shape[1:] != (4, 17):
        raise ValueError("expected one score per request and complete route")
    locked, costs = anchor(scores)
    fixed = np.empty_like(locked)
    group = np.empty((len(scores), len(blends)), int)
    for cost in np.unique(costs):
        market = MARKET[int(cost)]
        ids = np.flatnonzero(costs == cost)
        for offset in range(0, len(ids), 24):
            batch = ids[offset:offset + 24]
            raw = total(scores[batch], market.paths)
            pre = raw.argmax(1)
            fixed[batch] = market.paths[pre]
            maxima = np.maximum.reduceat(raw[:, market.order], market.starts, axis=1)
            forecast = continuation(market, raw, *shocks)
            for k, alpha in enumerate(blends):
                mix = maxima + alpha * (forecast - maxima)
                selected = mix.argmax(1)
                # An exact tie favors the commitment's first choice.
                row = np.arange(len(batch))
                original = market.id[pre]
                improve = mix[row, selected] > mix[row, original]
                group[batch, k] = np.where(improve, selected, original)
    return locked, costs, fixed, group


def firsts(costs, groups):
    result = np.empty((len(costs), 4), dtype=int)
    for cost in np.unique(costs):
        rows = np.flatnonzero(costs == cost)
        result[rows] = MARKET[int(cost)].first[groups[rows]]
    return result


def groups_of(costs, paths):
    result = np.empty(len(costs), int)
    for cost in np.unique(costs):
        market = MARKET[int(cost)]
        rows = np.flatnonzero(costs == cost)
        equal = (A[paths[rows, None, :]] == market.first[None, :, :]).all(2)
        assert np.all(equal.sum(1) == 1)
        result[rows] = equal.argmax(1)
    return result


def complete(costs, groups, predictions):
    """Maximize the sum of predicted late values, conditional on the first allocation."""
    final = np.empty((len(costs), 4), int)
    for cost in np.unique(costs):
        market = MARKET[int(cost)]
        rows = np.flatnonzero(costs == cost)
        members = market.members[groups[rows]]
        paths = market.paths[members]
        last = B[paths]
        values = sum(predictions[rows[:, None], i, last[:, :, i]] for i in range(4))
        values[members < 0] = -np.inf
        choice = values.argmax(1)
        final[rows] = paths[np.arange(len(rows)), choice]
    assert np.all(p.COST[final].sum(1) == costs)
    return final


def stream(actors):
    return np.vstack([q.stream(actors, seed) for seed in q.SEEDS])


def fit(net, prep, train, dev):
    if min(train[0]) < 0 or max(train[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("actor boundaries")
    tr, val = p.sample(net, prep, train), p.sample(net, prep, dev)
    mid, x, u, _ = p.select(tr, val, False)
    late, z, v, _ = p.select(tr, val, True)
    shocks = innovations(tr, x, z)
    batch = stream(dev[0])
    weight = balanced(dev[0][batch[:, 0]])
    early = np.c_[np.zeros(len(u)), u][batch]
    _, costs, _, groups = plan(early, shocks, BLENDS)
    all_values = np.zeros((len(v), 5, 5))
    all_values[:, 1:] = v.reshape(-1, 4, 5)
    moments = p.all_paths(net, prep, dev)[0]
    trace = []
    for option in groups.T:
        first = firsts(costs, option)
        observed = all_values[batch, first]
        paths = complete(costs, option, observed)
        trace.append(float(weight @ moments[batch, paths].mean(1)))
    policy = dict(mid=mid, late=late, shocks=shocks, blend=1.)
    digest = g.hash_model({**{"mid" + k: v for k, v in mid.items()},
                           **{"late" + k: v for k, v in late.items()},
                           "signal": shocks[0], "outcome": shocks[1]})
    return policy, dict(generator=g.hash_model(net), digest=digest, dev=trace)


def deliver(net, prep, policy, arm, words, audio, video):
    n = len(words)
    if n % 4 or arm not in ("A", "F", "G", "H", "U"):
        raise ValueError("expected whole quartets, arm A/F/G/H/U")
    if audio.shape != (n, 20, 40) or video.shape != (n, 5, 10, 10):
        raise ValueError("expected only visible prefixes")
    x, h, adapt, image, draft = q.start(net, prep, words, audio[:, :12], video[:, :3])
    scores = ridge_predict(x[:, p.MIDDLE], policy["mid"])
    mac = np.full(n, 2 * 54 * 32 + 32 * sum(WIDTH) + policy["mid"]["w"].size, int)
    begin = perf_counter_ns()
    early = np.c_[np.zeros(n), scores].reshape(-1, 4, 17)
    pair, costs, fixed, optimum = plan(early, policy["shocks"], [0., policy["blend"], 1.])
    original = groups_of(costs, pair)
    group = original if arm == "A" else optimum[:, {"F": 0, "G": 0, "H": 1, "U": 2}[arm]]
    first = firsts(costs, group).ravel()
    decision_ns = perf_counter_ns() - begin
    active = np.flatnonzero(first)
    output = [t.copy() for t in draft]

    def revise(actions, hidden, im):
        for j, width in enumerate(WIDTH):
            local = actions[active] == j + 1
            if local.any():
                rows = active[local]
                output[j][rows] = g.raw(net, prep, hidden[local], im[local], j)
                mac[rows] += 32 * width

    pred = np.zeros((n, 5))
    if len(active):
        revise(first, h[active], image[active])
        z, hh, picture = q.finish(net, prep, np.asarray(words)[active], audio[active], video[active],
                                  h[active], adapt[active], [d[active] for d in draft])
        mac[active] += 54 * 32
        late = policy["late"]
        for a in range(1, 5):
            local = first[active] == a
            if not local.any():
                continue
            cols = slice(5 * (a - 1), 5 * a)
            model = dict(late, w=late["w"][:, cols], b=late["b"][cols])
            pred[active[local]] = ridge_predict(z[local][:, p.LATE], model)
            mac[active[local]] += model["w"].size
    begin = perf_counter_ns()
    post = complete(costs, group, pred.reshape(-1, 4, 5))
    selected = pair if arm == "A" else fixed if arm == "F" else post
    decision_ns += perf_counter_ns() - begin
    assert np.array_equal(A[selected.ravel()], first)
    if len(active):
        revise(B[selected.ravel()], hh, picture)
    for j in range(1, 4):
        output[j] = np.rint(output[j].clip(0., 1.) * 255.) / 255.
    assert np.array_equal(mac, p.COST[selected.ravel()])
    assert np.array_equal(mac.reshape(-1, 4).sum(1), costs)
    assert np.all(costs <= 320000)
    return output, selected, mac, decision_ns

