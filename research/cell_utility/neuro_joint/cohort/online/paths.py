"""Squared-loss substitution, exact one-switch filter and recursive ridge updates."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

from ..samples import check
from ..support.panels import G

ARMS = ("adopt", "no_group", "constant", "selected", "all_groups",
        "fixed_group", "nearest4", "local", "static_no_group", "static_selected")
EPS = 1e-9
FIRST = np.array([.75, .125, .0625, .0625, 0., 0.])


def substitute(p, w):
    """Shapes are [draw, expert, step] and [draw, expert]."""
    e0 = np.einsum("ij,ijk->ik", w, np.exp(-2*p**2))
    e1 = np.einsum("ij,ijk->ik", w, np.exp(-2*(1-p)**2))
    return np.clip(.5 + .25*(np.log(e1)-np.log(e0)), 0., 1.)


def probabilities(state):
    return state[:, ::2].sum(axis=1), state[:, 1::2].sum(axis=1)


def transition(state, losses, t):
    """t is the number of completed dialogues. Transfer pending mass after scoring."""
    out = state * np.tile(np.exp(-2*losses), (1, 3))
    out /= out.sum(axis=1, keepdims=True)
    switch = out[:, 2:4]/(t+1)
    out[:, 2:4] -= switch
    out[:, 4:6] += switch[:, ::-1]
    return out


class Ridge:
    """Use raw linear residuals for ridge, clipped probabilities for scoring."""
    def __init__(self, gram, penalty, beta):
        identity = np.eye(len(gram))
        self.c = cho_solve(cho_factor(gram+penalty*identity), identity)
        self.beta = np.ascontiguousarray(beta).copy()

    def predict(self, x):
        return (self.beta.reshape(-1, x.shape[1]) @ x.T).reshape(*self.beta.shape[:-1], len(x))

    def observe(self, x, y, raw):
        # Each entire dialogue has weight one. Use the size only at feedback.
        z = x @ self.c
        factor = cho_factor(len(y)*np.eye(len(y)) + z @ x.T, check_finite=False)
        gain = cho_solve(factor, z, check_finite=False)
        self.c -= z.T @ gain
        self.c = .5*(self.c+self.c.T)
        self.beta.reshape(-1, x.shape[1])[:] += (y-raw.reshape(-1, len(y))) @ gain


def frontier(loss, candidates):
    """Check all prefix constraints simultaneously. Earlier switches remain eligible."""
    cumulative = loss.cumsum(axis=0)
    a, s, mix, bank = (cumulative[:, :, ARMS.index(k)]
                       for k in ("no_group", "selected", "adopt", "all_groups"))
    fixed = np.minimum(a, s)
    t = np.arange(1, len(a)+1)[:, None]
    def swapped(charge):
        return np.minimum(s + np.minimum.accumulate(a-s+charge, axis=0),
                          a + np.minimum.accumulate(s-a+charge, axis=0))
    best = np.minimum(fixed, swapped(0.))
    all_fixed = candidates.cumsum(axis=0)
    restricted = np.minimum(a+.5*np.log(4/3), s+.5*np.log(8))
    bound = np.minimum(restricted, swapped(.5*np.log(16*t*(t+1))))
    bank_bound = np.minimum(a+.5*np.log(4/3), all_fixed[:, :, 1:].min(axis=-1)+.5*np.log(52))
    check(np.max(np.abs(a-all_fixed[:, :, 0])) < EPS, "baseline")
    check(np.max(mix-bound) <= EPS and np.max(bank-bank_bound) <= EPS, "prefix guarantee")
    def details(diff):
        return dict(mean_terminal=float(diff[-1].mean()), worst_terminal=float(diff[-1].max()),
                    worst_prefix=float(diff.max(initial=0.)))
    return dict(no_group=details(mix-a), selected=details(mix-s), best_fixed=details(mix-fixed),
                best_switch=details(mix-best), all_vs_no_group=details(bank-a),
                all_vs_best=details(bank-all_fixed.min(axis=-1)),
                min_slack=float((bound-mix).min()), min_all_slack=float((bank_bound-bank).min()))


def replay(sequence, gram, models, indices, coefficients):
    """One receiver, many independent supplier realizations, fixed within-dialogue state."""
    r = len(models)
    idx = np.arange(r)
    selected, centroid = indices[:, 0]+1, indices[:, -1]+1
    alpha = coefficients[:, :1]
    base = Ridge(gram, 4., models[:, :G+2])
    local = Ridge(gram, .5, models[:1, G+3])
    check(np.allclose(models[:, G+3], local.beta, rtol=0., atol=EPS), "local")
    initial = np.stack([models[:, 0], models[idx, selected]], axis=1)
    state = np.tile(FIRST, (r, 1))
    fixed_mass = np.stack(probabilities(state), axis=1)
    bank = np.tile(np.r_[.75, np.full(G, .25/G)], (r, 1))
    losses, hits, candidates, weights = [], [], [], []
    for t, (x, y) in enumerate(sequence, 1):
        raw, raw_local = base.predict(x), local.predict(x)
        probs, loc = np.clip(raw, 0., 1.), np.clip(raw_local, 0., 1.)
        fixed = np.clip(initial @ x.T, 0., 1.)
        a = probs[:, 0]
        s = a + alpha*(probs[idx, selected]-a)
        static_s = fixed[:, 0] + alpha*(fixed[:, 1]-fixed[:, 0])
        pair = np.stack([a, s], axis=1)
        w = np.stack(probabilities(state), axis=1)
        weights.append(w[:, 1])
        all_p = probs[:, :G+1]
        output = np.stack([substitute(pair, w), a, substitute(pair, fixed_mass), s,
                           substitute(all_p, bank), probs[idx, centroid], probs[:, G+1],
                           np.broadcast_to(loc, a.shape), fixed[:, 0], static_s], axis=1)
        # Reveal this dialogue only now. No current outcome influences its own probabilities.
        cost = ((output-y)**2).mean(axis=-1)
        individual = ((all_p-y)**2).mean(axis=-1)
        losses.append(cost)
        candidates.append(individual)
        hits.append(((output >= .5) == y).mean(axis=-1))
        state = transition(state, cost[:, [1, 3]], t)
        bank *= np.exp(-2*individual)
        bank /= bank.sum(axis=1, keepdims=True)
        base.observe(x, y, raw)
        local.observe(x, y, raw_local)
    loss, path = np.stack(losses), np.stack(weights)
    check(np.isfinite(loss).all() and np.allclose(path[0], .1875), "trajectory")
    active = alpha[:, 0] > 0
    adoption = dict(active=float(active.mean()), mean_mass=float(path.mean()),
                    last_mass=float(path[-1].mean()), raised=float((path[-1] > .1875+1e-12).mean()),
                    lowered=float((path[-1] < .1875-1e-12).mean()),
                    majority=float((path[-1] > .5).mean()),
                    active_mass=float(np.mean(path * active)))
    return dict(brier=loss.mean(axis=(0, 1)), hit=np.mean(hits, axis=(0, 1)),
                first8=loss[:8].mean(axis=(0, 1)), first16=loss[:16].mean(axis=(0, 1)),
                regret=frontier(loss, np.stack(candidates)), adoption=adoption)
