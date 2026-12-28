"""Finite two-stage Bellman policy with an exact per-sensor inventory."""
from itertools import permutations
import numpy as np

ARMS = list(permutations(range(4), 2))
BITS = np.arange(4)
MASK = (np.arange(16)[:, None] >> BITS & 1).astype(bool)
LEGAL = np.array([np.flatnonzero(MASK[:, a] & ~MASK[:, b]) for a, b in ARMS])
# 14 nonconstant masks. Each admits at least one different first read per job.
GROUPS = 4


def margin(x):
    r = np.sort(x, axis=-1)
    return r[..., -1] - r[..., -2]


def buckets(scores, edges):
    return (margin(scores)[..., None] > edges).sum(-1)


def fit(x, y):
    # Coarse sensor confidence, refined sensor reliability. Quantile cuts are
    # learned on training only. Discrete ties stay in the lower bin.
    d, f = x[:, 0], x[:, 1]
    edge = np.quantile(margin(d), np.arange(1, 16)/16, axis=0).T
    cut = np.quantile(margin(f), [.04, .15, .4], axis=0).T
    i, j = buckets(d, edge), buckets(f, cut)
    coarse = np.empty((4, 16))
    prob = np.empty((4, 16, GROUPS))
    posterior = np.empty_like(prob)
    for k in BITS:
        low = (d[:, k].argmax(1) != y[:, k])
        high = (f[:, k].argmax(1) != y[:, k])
        # Partial pooling to each channel's empirical detailed reliability.
        cnt = np.bincount(j[:, k], minlength=GROUPS)
        err = np.bincount(j[:, k], high, minlength=GROUPS)
        rate = (err + .5) / (cnt + 1)
        for b in range(16):
            use = i[:, k] == b
            coarse[k, b] = (low[use].sum() + .5) / (use.sum() + 1)
            n = np.bincount(j[use, k], minlength=GROUPS)
            errors = np.bincount(j[use, k], high[use], minlength=GROUPS)
            prob[k, b] = (n + 1) / (n.sum() + GROUPS)
            posterior[k, b] = (errors + 32 * rate) / (n + 32)
    return dict(edge=edge, cut=cut, coarse=coarse, prob=prob, posterior=posterior)


def moment(p, eta):
    # p is the vector of conditional error probabilities.
    if eta == 0:
        return .45 * (1 - np.prod(1 - p, axis=-1)) + .55 * p.mean(-1)
    whole = np.exp(.45 * eta)
    step = np.expm1(.55 * eta / 4)
    return whole * np.prod(1 + step * p, axis=-1) - (whole - 1) * np.prod(1 - p, axis=-1)


def plan(model, coarse, eta=3., balanced=False, commit_only=False):
    """Only initial scores enter. For every first choice return a continuation table."""
    if (coarse.ndim != 4 or coarse.shape[1:] != (2, 4, 4) or not len(coarse)
            or not np.isfinite(coarse).all() or not 0 <= eta <= 10):
        raise ValueError("invalid initial state")
    n = len(coarse)
    i = buckets(coarse, model["edge"])
    p = model["prob"][BITS, i]
    q = model["posterior"][BITS, i]
    fine = np.sum(p*q, axis=-1)
    low = model["coarse"][BITS, i]
    # mask indexes all detailed channels assigned to job zero.
    task = np.stack((MASK, ~MASK), axis=0)
    errors = np.where(task, fine[:, :, None], low[:, :, None])
    cost = moment(errors, eta).mean(axis=1)
    feasible = (MASK.sum(1) == 2) if balanced else np.arange(16) % 15 != 0
    cost[:, ~feasible] = np.inf
    idx = np.arange(n)
    static = cost.argmin(1)
    # Canonical first pair for precommitment. Optimizing the first pair is
    # allowed to change the eventual assignment even if this baseline ties.
    canonical = ((LEGAL[:, :, None] == static).any(1)).argmax(0)
    best = cost[idx, static].copy()
    if commit_only:
        return dict(static=static, price=best)
    # Each conditional moment is affine in the revealed coordinate. Use
    # two endpoints, avoiding a full path tensor over 4 x 4 observations.
    endpoints = []
    for job in range(2):
        slopes = []
        for k in BITS:
            e = errors[:, job].copy()
            e[..., k] = 1.
            end = moment(e, eta)
            e[..., k] = 0.
            slopes.append(.5 * (end - moment(e, eta)))
        endpoints.append(np.stack(slopes, axis=1))
    valuations, tables = [], []
    for a, (u, v) in enumerate(ARMS):
        keys = LEGAL[a]
        terms = []
        for job, channel in enumerate((u, v)):
            correction = q[:, job, channel] - fine[:, job, channel, None]
            terms.append(correction[:, :, None] * endpoints[job][:, channel, keys][:, None])
        conditional = (cost[:, keys][:, None, None] +
                       terms[0][:, :, None] + terms[1][:, None, :])
        table = conditional.argmin(-1)
        valuation = np.einsum("nik,ni,nk->n", conditional.min(-1), p[:, 0, u], p[:, 1, v])
        valuations.append(valuation)
        tables.append(keys[table])
    values = np.stack(valuations, axis=1)
    # Canonical tie break protects near-identical values against BLAS order.
    start = (values <= values.min(1)[:, None] + 1e-12).argmax(1)
    if np.any(values[idx, start] > best + 2e-12):
        raise ArithmeticError("value of optional feedback is negative")
    tables = np.stack(tables, axis=1)
    return dict(static=static, price=best, dynamic_price=values[idx, start],
                dynamic=(start, tables[idx, start]),
                reallocate=(canonical, tables[idx, canonical]))


def execute(model, decision, observe):
    """observe(rows, job, channel) must return only the purchased scores."""
    a, table = decision
    n = len(a)
    jobs = np.arange(n)
    first = np.asarray(ARMS)[a]
    z = np.empty((n, 2), dtype=int)
    used = np.full((n, 4), -1, dtype=int)
    updates = np.empty((n, 4, 4))

    def acquire(rows, j, k):
        if np.any(used[rows, k] >= 0):
            raise ValueError("duplicate charge")
        used[rows, k] = j
        score = np.asarray(observe(rows, j, k))
        if score.shape != (len(rows), 4) or not np.isfinite(score).all():
            raise ValueError("invalid response")
        updates[rows, k] = score
        return score

    for j in (0, 1):
        for k in BITS:
            rows = jobs[first[:, j] == k]
            if len(rows):
                z[rows, j] = buckets(acquire(rows, j, k), model["cut"][k])
    mask = table[jobs, z[:, 0], z[:, 1]]
    if not np.all((LEGAL[a] == mask[:, None]).any(1)):
        raise ValueError("infeasible recourse")
    for k in BITS:
        for j in (0, 1):
            rows = jobs[(used[:, k] < 0) & (MASK[mask, k] == (j == 0))]
            if len(rows):
                acquire(rows, j, k)
    if not np.array_equal(used, (~MASK[mask]).astype(int)):
        raise ArithmeticError("inventory mismatch")
    return mask, updates
