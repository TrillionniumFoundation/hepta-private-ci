"""Fixed features versus projection-only refresh, complete refresh and signed hashing."""
from time import perf_counter_ns

import numpy as np
from sklearn.base import clone
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

import hybrid as h
from . import clinc as c, class_stream as s

MODES = ("F", "P", "R", "H")
PANELS = ("old", "new", "total")


class Embedding:
    def __init__(self, vectors, svd=None, mean=None, sd=None):
        self.vectors, self.svd = vectors, svd
        self.mean, self.sd = mean, sd

    def transform(self, texts):
        a = self.vectors.transform(texts)
        if self.svd is None:
            z = a.toarray()*np.sqrt(96.)
        else:
            z = (self.svd.transform(normalize(a))-self.mean)/self.sd
        return h.augment(z)

    def bytes(self):
        if self.svd is None:
            return 0
        return (self.svd.components_.nbytes+self.mean.nbytes+self.sd.nbytes
                + sum(v.idf_.nbytes for _, v in self.vectors.transformer_list))


def initial(texts, labels):
    state, x = c.fit_features(texts, np.eye(60)[labels])
    vectors, _, transform, mean, sd = state
    return Embedding(vectors, transform, mean, sd), x


def hashed():
    return Embedding(HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                                       n_features=96, alternate_sign=True, norm="l2"))


def rebuild(mode, texts, frozen):
    if mode == "R":
        vectors = clone(frozen)
        sparse = vectors.fit_transform(texts)
    elif mode == "P":
        vectors = frozen
        sparse = vectors.transform(texts)
    else:
        raise ValueError("refresh only applies to P/R")
    svd = TruncatedSVD(n_components=96, n_iter=4, random_state=17)
    z = svd.fit_transform(normalize(sparse))
    mean, sd = z.mean(axis=0), z.std(axis=0)
    sd[sd < 1e-10] = 1.
    return Embedding(vectors, svd, mean, sd), h.augment((z-mean)/sd)


def linear_gd(x, y, steps=120):
    """Optimal constant step in the spectral norm of the SPD iteration."""
    a = x.T @ x+h.RIDGE*np.eye(x.shape[1])
    rhs = x.T @ y
    values = np.linalg.eigvalsh(a)
    lo, hi = float(values[0]), float(values[-1])
    if lo <= 0:
        raise ArithmeticError("normal equations not positive definite")
    eta = 2./(lo+hi)
    w = np.zeros_like(rhs)
    for _ in range(steps):
        w -= eta*(a @ w-rhs)
    return w, dict(eta=eta, condition=hi/lo, factor=(hi-lo)/(hi+lo), steps=steps)


def error(x, y, w, best, schedule):
    delta = w-best
    norm = float(np.linalg.norm(delta))
    bound = float(schedule["factor"]**schedule["steps"]*np.linalg.norm(best))
    loss_gap = float((np.sum((x @ delta)**2)+h.RIDGE*np.sum(delta*delta))/(2*len(x)))
    if norm > bound+1e-9:
        raise ArithmeticError("constant-step bound")
    return dict(weight_gap=norm, norm_bound=bound, loss_gap=loss_gap)


def per_class(pred, truth, active):
    ix = np.isin(truth, active)
    y = truth[ix]
    if len(pred) != len(y) or not np.isfinite(pred).all():
        raise ValueError("invalid prediction shape or score")
    counts = np.bincount(y, minlength=120)[active]
    if len(active) < 1 or counts.min() <= 0:
        raise ValueError("missing evaluation class")
    success = active[pred.argmax(axis=1)] == y
    return np.bincount(y, weights=success, minlength=120)[active]/counts


def summary(acc, active):
    old = active < 60
    return dict(old=float(acc[old].mean()), new=float(acc[~old].mean()) if np.any(~old) else None,
                total=float(acc.mean()))


def one_shot(mode, chunks, fixed):
    """Standalone endpoint cost. P needs an initial vocabulary but no initial SVD."""
    texts = [row for rows, _ in chunks for row in rows]
    labels = np.concatenate([y for _, y in chunks])
    start = perf_counter_ns()
    if mode == "H":
        state = hashed()
        x = state.transform(texts)
    elif mode == "F":
        state, first = initial(*chunks[0])
        x = np.vstack([first, *(state.transform(batch) for batch, _ in chunks[1:])])
    else:
        vectors = clone(fixed).fit(chunks[0][0]) if mode == "P" else fixed
        state, x = rebuild(mode, texts, vectors)
    features = s.elapsed(start)
    start = perf_counter_ns()
    head = s.solve_history(x, labels, np.arange(120))
    solve = s.elapsed(start)
    return state, head, dict(features_ms=features, head_ms=solve, combined_ms=features+solve)


def contrast(q, mode):
    f_b, f_l = q["F"]["bp"], q["F"]["ridge"]
    x_b, x_l = q[mode]["bp"], q[mode]["ridge"]
    feature = ((x_b-f_b)+(x_l-f_l))/2
    head = ((f_l-f_b)+(x_l-x_b))/2
    total = x_l-f_b
    if abs((feature+head)-total) > 1e-12:
        raise ArithmeticError("factor decomposition")
    return dict(feature=feature, model=head, total=total, interaction=(x_l-x_b)-(f_l-f_b))


def resample(values, domains, seed=931):
    """Each domain contributes the same number of old and novel intents."""
    if values.shape != (120,) or domains.shape != values.shape:
        raise ValueError("needs 120 class effects")
    rng = np.random.default_rng(seed)
    panels = []
    for mask in (np.arange(len(values)) < 60, np.arange(len(values)) >= 60):
        groups = [np.flatnonzero((domains == d) & mask) for d in range(10)]
        if any(len(group) != 6 for group in groups):
            raise ValueError("unbalanced strata")
        draws = np.column_stack([rng.choice(g, (5000, len(g))) for g in groups])
        panels.append(values[draws].mean(axis=1))
    panels.append((panels[0]+panels[1])/2.)
    return {name: np.quantile(samples, [.025, .975]).tolist()
            for name, samples in zip(PANELS, panels, strict=True)}


def analyze(endpoints, paths, domains):
    effects = {}
    for metric in PANELS:
        q = {mode: {method: records[method]["accuracy"][metric] for method in ("bp", "ridge")}
             for mode, records in endpoints.items()}
        p = {m: q[m]["ridge"] for m in MODES}
        effects[metric] = dict(decomposition={m: contrast(q, m) for m in MODES[1:]},
                               projection=p["P"]-p["F"], vocabulary_after_p=p["R"]-p["P"],
                               refreshed=p["R"]-p["F"], hash_delta=p["H"]-p["R"])
    shifts = np.asarray(endpoints["R"]["ridge"]["classes"])-endpoints["F"]["ridge"]["classes"]
    costs = {m: sum(point["features_ms"]+point["head_ms"] for point in path[:7])
             for m, path in paths.items()}
    rebuilt = effects["new"]["refreshed"] >= .10 and effects["old"]["refreshed"] >= -.03
    hashed_ok = all(effects[k]["hash_delta"] >= -.03 for k in PANELS) and costs["H"] < costs["R"]
    return dict(effects=effects, refreshed_intervals=resample(shifts, domains),
                cumulative_ms=costs, rebuild_passes=rebuilt, hash_passes=hashed_ok)
