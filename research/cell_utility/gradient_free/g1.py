"""A hidden column is synthesized from discrete class and error-rank targets."""

import numpy as np

import hybrid as h


def tails(values, k):
    """Rank-bin target in {-1, 0, 1}. A tie at a boundary has no assigned sign."""
    lo, hi = np.partition(values, (k, len(values)-k-1))[[k, len(values)-k-1]]
    return (values > hi).astype(float) - (values < lo)


def targets(y, scores, rng):
    """Use predictions without access to the removed unit or its output coefficients."""
    n = len(y)
    labels = y.argmax(axis=1)
    rivals = scores.copy()
    rivals[np.arange(n), labels] = -np.inf
    competitor = rivals.argmax(axis=1)
    margin = scores[np.arange(n), labels] - rivals[np.arange(n), competitor]
    order = np.argsort(margin, kind="stable")
    anchor = rng.choice(order[:max(n//20, 1)])
    a, b = labels[anchor], competitor[anchor]
    hard = np.zeros(n, dtype=bool)
    hard[order[:max(n//4, 1)]] = True
    da = y[:, a] - scores[:, a]
    db = y[:, b] - scores[:, b]
    pair = y[:, a] - y[:, b]
    small = max(1, n//10)
    codes = np.column_stack((
        tails(da, small), tails(db, small), tails(da-db, small),
        tails(da-db, max(1, n//3)), pair, pair*hard,
        (2*y[:, a]-1)*hard, (2*y[:, b]-1)*hard,
    ))
    return .8*codes


def proposed(x, gram, code, old, rng, step):
    """Eight regressions, their signed combinations, and eight random probes."""
    b = np.linalg.solve(gram, x.T @ np.arctanh(code))
    rms = np.sqrt(np.mean((x @ b)**2, axis=0))
    b = b / np.maximum(rms, 1e-8)
    groups = [b]
    for size in (.2, .6):
        groups.extend((old+size*b, old-size*b))
    random = rng.normal(size=(len(old), 4))
    random *= (.5 / np.sqrt(1+(step-1)//h.WIDTH)) / np.linalg.norm(random, axis=0)
    return np.column_stack([old, *groups, old+random, old-random])


def replace(x, y, b, hidden, gram, rng, step):
    index = (step-1) % b.shape[1]
    rest = np.delete(hidden, index, axis=1)
    scores = rest @ h.readout(rest, y)
    code = targets(y, scores, rng)
    candidates = proposed(x, gram, code, b[:, index:index+1], rng, step)
    features = np.tanh(x @ candidates)
    features[:, 0] = hidden[:, index]
    values = h.column_scores(rest, y, features, candidates)
    best = int(np.argmax(values))
    if values[best] <= values[0] + 1e-10:
        return "kept"
    b[:, index] = candidates[:, best]
    hidden[:, index] = features[:, best]
    return "random" if best > 40 else ("direct" if best <= 8 else "combination")


def init(x, y, seed):
    rng = np.random.default_rng(seed)
    b = rng.normal(scale=1/np.sqrt(x.shape[1]), size=(x.shape[1], h.WIDTH))
    # Advance the same initial stream as every HYBRID arm.
    w = rng.normal(scale=.1/np.sqrt(h.WIDTH), size=(h.WIDTH+1, y.shape[1]))
    return rng, b, w


def train(data, seed, checkpoints=h.CHECKPOINTS, replace_fn=replace):
    x, y, dev, truth = data
    rng, b, _ = init(x, y, seed)
    hidden = h.hidden(x, b)
    gram = x.T @ x + h.RIDGE*np.eye(x.shape[1])
    counts = dict(kept=0, random=0, direct=0, combination=0)
    previous = np.inf
    for step in range(max(checkpoints)+1):
        if step:
            counts[replace_fn(x, y, b, hidden, gram, rng, step)] += 1
        if step in checkpoints:
            w = h.readout(hidden, y)
            scores = h.inspect(hidden, y, b, w, dev, truth)
            if scores["fit"] > previous + 1e-11:
                raise ArithmeticError("increase in profiled loss")
            previous = scores["fit"]
            yield dict(step=step, **scores)
    yield dict(counts=counts, hidden_bp=0, output_bp=0,
               state=h.hashlib.sha256(b.tobytes()+w.tobytes()).hexdigest())
