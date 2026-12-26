"""Exact finite experts via three cumulative moments. Weights never inspect current feedback."""
import numpy as np

from ..online.paths import Ridge, substitute
from ..samples import check

ALPHA = np.r_[0., np.tile(np.arange(1, 17)/16., 4)]
CURVE = np.r_[0, np.repeat(np.arange(4), 16)]
INNER = np.full(65, .125/62)
INNER[[0, 16, 48]] = [.375, .375, .125]
OUTER = np.array([.5, .125, .25, .125])
REDUCED = np.array([.5, .25, .25])
ARMS = ("local", "global", "centroid", "nearest4", "selected", "cool16", "cool64", "cool256",
        "simple", "by_centroid", "by_nearest", "by_selected", "organized", "no_selection")
REGRETS = ("simple_local", "simple_global", "simple_cool64", "simple_oracle", "organized_simple",
           "organized_local", "organized_oracle", "reduced_oracle")
WEIGHTS = ("effective_global", "local_path", "full_global", "outer_global", "outer_centroid",
           "outer_nearest4", "outer_selected")
EPS = 1e-9


def curves(t):
    return np.array([1., 16/(16+t-1), 64/(64+t-1), 256/(256+t-1)])


def normalizer(logits):
    peak = logits.max(axis=-1, keepdims=True)
    weights = np.exp(logits-peak)
    total = weights.sum(axis=-1, keepdims=True)
    return weights/total, (peak+np.log(total))[..., 0]


def inner(h, d):
    """Express each candidate's cumulative loss relative to L."""
    return normalizer(np.log(INNER)+4*ALPHA*h[..., CURVE]-2*ALPHA**2*d[..., CURVE])


def continuous_gain(h, d):
    best = np.clip(np.divide(h, d, out=np.zeros_like(h), where=d > 0), 0., 1.)
    return 2*best*h-best**2*d


def forecast(raw, alpha, h, d, cumulative, t):
    """raw contains local, global, centroid, four-neighbor and old selected group."""
    p = np.clip(raw, 0., 1.)
    p[:, 4] = p[:, 1]+alpha[:, None]*(p[:, 4]-p[:, 1])
    local = p[:, :1]
    gap = p[:, 1:]-local
    n, _, m = gap.shape
    f = curves(t)
    retain = ALPHA*f[CURVE]
    w, _ = inner(h, d)
    grid = local[:, :, None, :] + retain[:, None]*gap[:, :, None, :]
    values = substitute(grid.reshape(n*4, -1, m), w.reshape(n*4, -1)).reshape(n, 4, m)
    outer, _ = normalizer(np.log(OUTER)-2*cumulative[:, 8:12])
    smaller, _ = normalizer(np.log(REDUCED)-2*cumulative[:, 8:11])
    org = substitute(values, outer)
    reduced = substitute(values[:, :3], smaller)
    repeated = substitute(np.broadcast_to(values[:, :1], values.shape), outer)
    check(np.max(np.abs(repeated-values[:, 0])) < EPS, "duplicate path identity")
    fixed = local + f[None, 1:, None]*gap[:, :1]
    all_p = np.concatenate([p, fixed, values, org[:, None], reduced[:, None]], axis=1)
    weights = np.column_stack([w[:, 0] @ retain, w[:, 0, 0], w[:, 0, 16], outer])
    return all_p, weights


def observe(h, d, p, y, t):
    gap = p[:, 1:5] - p[:, :1]
    h += ((y-p[:, :1])*gap).mean(axis=-1)[..., None] * curves(t)
    d += (gap**2).mean(axis=-1)[..., None] * curves(t)**2


def bounds(h, d, cumulative):
    """Check both mixture potentials and every continuous oracle family for this prefix."""
    _, log_sum = inner(h, d)
    _, log_outer = normalizer(np.log(OUTER)-2*cumulative[:, 8:12])
    _, log_reduced = normalizer(np.log(REDUCED)-2*cumulative[:, 8:11])
    l = cumulative[:, 0]
    m = cumulative[:, 8:12]
    o = cumulative[:, 12]
    u = cumulative[:, 13]
    residuals = [np.min(l[:, None]-.5*log_sum-m), np.min(-.5*log_outer-o),
                 np.min(-.5*log_reduced-u)]
    best = l[:, None, None]-continuous_gain(h, d)
    cap = best+.5*np.log(1/INNER.min())+d/1024
    residuals += [np.min(cap-m[..., None]), np.min(cap-.5*np.log(OUTER[:, None])-o[:, None, None]),
                  np.min(cap[:, :3]-.5*np.log(REDUCED[:, None])-u[:, None, None])]
    check(min(residuals) >= -EPS, "prefix bounds")
    r = np.column_stack([m[:, 0]-l, m[:, 0]-cumulative[:, 1], m[:, 0]-cumulative[:, 6],
                         m[:, 0]-best[:, 0].min(axis=-1), o-m[:, 0], o-l,
                         o-best.min(axis=(1, 2)), u-best[:, :3].min(axis=(1, 2))])
    return r, np.array([min(residuals[:3]), min(residuals[3:]), d.max()/1024])


def replay(sequence, beta, gram, alpha, reg):
    n = len(beta)
    state = Ridge(gram, reg, beta)
    h, d = np.zeros((n, 4, 4)), np.zeros((n, 4, 4))
    cumulative = np.zeros((n, len(ARMS)))
    loss, weights, regret, slack = [], [], [], []
    for t, (x, y) in enumerate(sequence, 1):
        raw = state.predict(x)
        p, w = forecast(raw, alpha, h, d, cumulative, t)
        # The dialogue is complete. Only now disclose labels to all candidates.
        cost = ((p-y)**2).mean(axis=-1)
        cumulative += cost
        observe(h, d, p, y, t)
        state.observe(x, y, raw)
        r, diag = bounds(h, d, cumulative)
        loss.append(cost)
        weights.append(w)
        regret.append(r)
        slack.append(diag)
    loss, weights, regret, slack = map(np.stack, (loss, weights, regret, slack))
    check(np.isfinite(loss).all() and np.isfinite(weights).all(), "finite paths")
    return dict(brier=loss.mean(axis=(0, 1)), first8=loss[:8].mean(axis=(0, 1)),
                first16=loss[:16].mean(axis=(0, 1)), first=weights[0].mean(axis=0),
                last=weights[-1].mean(axis=0), average=weights.mean(axis=(0, 1)),
                terminal=regret[-1].mean(axis=0), worst=regret.max(axis=(0, 1), initial=0.),
                min_slack=slack[:, :2].min(axis=0), max_rounding=float(slack[:, 2].max()))
