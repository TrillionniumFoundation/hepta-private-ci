"""One program family can fit a reader, a worker writer, or a writer of writers."""
import itertools
import numpy as np

GENES = np.array(list(itertools.product(range(4), repeat=4)))
P = len(GENES)
LAMBDA = np.array([.001, .02, .25, 5.])
DECAY = np.array([1., .8, .5, .0])
PRIOR = np.array([0., .25, .55, 1.])
ROOT = 131  # lambda .25, cumulative ledger, linear response, gate/diagonal prior
UCB = 67    # fixed external author, lambda .02, cumulative, linear response
B = 6


def center(x, axis=-1):
    return x - x.mean(axis, keepdims=True)


def features(gate, n):
    """Only each row's six validation rates and sample size. No across-row normalization."""
    g = center(gate)/.04
    xbar = gate.mean(1, keepdims=True)
    large = np.log(n[:, None]/100.)
    difficulty = (xbar - .8)*4.
    within = np.column_stack([center(g[:, [0, 1, 5]]), center(g[:, [2, 3, 4]])])
    w = within[:, [0, 1, 3, 4, 5, 2]]
    s = np.sqrt(.1 + np.mean(g*g, axis=1, keepdims=True))
    common = np.stack([g, w, g/s, w/s, g*large, w*large, g*difficulty,
                       w*difficulty, g*np.abs(g), w*np.abs(w)], axis=2)
    offset = np.broadcast_to(np.eye(B), (len(g), B, B))
    dummies = np.concatenate([offset, offset*large[:, :, None], offset*difficulty[:, :, None],
                              offset*g[:, :, None], offset*(g/s)[:, :, None]], axis=2)
    return center(np.concatenate([common, dummies], axis=2), axis=1)


def transform(y, kind):
    """The same four teaching signals are available at all three levels."""
    y = center(y)
    rank = np.sign(y[..., :, None] - y[..., None, :]).mean(-1)
    bank = np.stack([y, np.clip(y, -1., 1.), np.tanh(y), rank], axis=1)
    return bank[np.arange(len(y)), kind]


def moments(x, y, age, code, p0):
    """N parallel programs. x is N x group x alternatives x width. y is N x group x alternatives."""
    l, d, t, h = GENES[code].T
    N, m, a, k = x.shape
    x = center(x, 2).reshape(N, m*a, k)
    z = transform(y, t).reshape(N, m*a, 1)
    weight = np.repeat(DECAY[d, None]**age[None], a, axis=1)[:, :, None]
    weight /= weight.sum(axis=1, keepdims=True)
    gram = x.transpose(0, 2, 1) @ (x*weight)
    cross = x.transpose(0, 2, 1) @ (z*weight)
    if p0 is None:
        # Single-coordinate proxy for a prior in the two writer roles.
        p0 = cross[:, :, 0]/(.2 + np.diagonal(gram, axis1=1, axis2=2))
    a = gram + LAMBDA[l, None, None]*np.eye(k)
    b = cross + (LAMBDA[l]*PRIOR[h])[:, None, None]*p0[:, :, None]
    return a, b


def solve(x, y, age, code, p0=None):
    A, b = moments(x, y, age, code, p0)
    w = np.linalg.solve(A, b)[..., 0]
    return w


def readout(x, y, age):
    """Compile all 256 worker hypotheses using past credits only. Cache shared normal equations."""
    layers = []
    # Separate the four response targets and compute all 16 penalty/prior choices in batch.
    p0 = np.eye(x.shape[-1])[0]
    for d in range(4):
        codes = np.where(GENES[:, 1] == d)[0]
        unique = codes.reshape(4, 4, 4)[0, :, 0]
        X = np.broadcast_to(x, (4, *x.shape))
        Y = np.broadcast_to(y, (4, *y.shape))
        G, H = moments(X, Y, age, unique, np.tile(p0, (4, 1)))
        G = G[0] - LAMBDA[0]*np.eye(x.shape[-1])
        l, _, t, h = GENES[codes].T
        A = G[None] + LAMBDA[l, None, None]*np.eye(x.shape[-1])
        b = H[t] + (LAMBDA[l]*PRIOR[h])[:, None, None]*p0[None, :, None]
        layers.append((codes, np.linalg.solve(A, b)[..., 0]))
    w = np.empty((P, x.shape[-1]))
    for codes, values in layers:
        w[codes] = values
    return w


def predict(x, w):
    return (x @ w.T).transpose(2, 0, 1).round(11)


def reward(pred, y, smooth=0.):
    """Within every group, the current policy picks a single action. Optional proxy only for training."""
    acc = y[np.arange(len(y))[None, :], pred.argmax(-1)]
    if smooth == 0.:
        return acc
    soft = np.exp((pred-pred.max(2, keepdims=True))*3.)
    soft /= soft.sum(2, keepdims=True)
    return (1.-smooth)*acc + smooth*(soft*y[None]).sum(2)


PHI = np.eye(4)[GENES].reshape(P, -1)-.25


def model_scores(history, authors, mode, proposal_x=None):
    """Predict the value of each candidate rule from the ledger of actually offered rules."""
    n = len(authors)
    candidates = PHI[None] if proposal_x is None else proposal_x
    if not history or mode == "uniform":
        return np.zeros((n, candidates.shape[1]))
    design = np.stack([i for i, _ in history], 1)
    labels = np.stack([r for _, r in history], 1)
    if mode == "cold":
        design, labels = design[:, -1:], labels[:, -1:]
    if mode == "frozen":
        authors = np.full(n, ROOT)
    if mode == "external":
        authors = np.full(n, UCB)
    age = np.arange(design.shape[1]-1, -1, -1)
    A, b = moments(design, labels, age, authors, None)
    w = np.linalg.solve(A, b)
    score = (candidates @ w)[:, :, 0]
    if mode == "external":
        lev = np.linalg.solve(A, candidates.transpose(0, 2, 1))
        lev = np.sqrt(np.maximum(0., (candidates * lev.transpose(0, 2, 1)).sum(2)))
        score += .08*lev*labels.std((1, 2))[:, None]
    return score


def shortlist(parent, tickets):
    """Draw without replacement. First slot is the incumbent. Ties later follow the original ticket."""
    values = np.where(np.arange(P) == parent[:, None], np.inf, tickets)
    return np.column_stack([parent, np.argsort(values, axis=1)[:, :32]])


def preview(worker, author, past_w, tickets, variant):
    t0, t1 = tickets
    n, m = len(author), 33
    authors = shortlist(author, t0)
    alternatives = shortlist(worker, t1)
    # Every author writes from the same menu. Preview only its proposed indices, never their values.
    ids = []
    for a in range(0, n, 8):
        end = min(n, a+8)
        past = [(np.repeat(x[a:end], m, 0), np.repeat(y[a:end], m, 0)) for x,y in past_w]
        w = model_scores(past, authors[a:end].ravel(), "self")
        ids.append(w.reshape(end-a, m, P))
    predicted = np.concatenate(ids)
    prefs = np.take_along_axis(predicted, alternatives[:, None, 1:], axis=2)
    rank = np.argsort(-prefs.round(11), axis=2, kind="stable")[:, :, :3]
    intent = np.take_along_axis(alternatives[:, None, 1:], rank, axis=2)
    # Behavioral features describe what an author actually proposes under this history.
    design = PHI[authors] if variant == "code" else PHI[intent].mean(2)
    return authors, design, intent


def proposals(worker, author, past_a, style, alternatives):
    authors, design, intent, variant = alternatives
    n = len(author)
    value = model_scores(past_a, author, style, design)
    order = np.argsort(-value[:, 1:].round(11), axis=1, kind="stable") + 1
    chosen = np.zeros((n, 4), dtype=int)
    idx = np.arange(n)
    for k in range(1, 4):
        remaining = order.copy()
        blocked = (remaining[:, :, None] == chosen[:, None, :k]).any(-1)
        if variant == "coverage":
            previous = intent[idx[:, None], chosen[:, :k]].reshape(n, -1)
            novel = (intent[idx[:, None], order, :, None] != previous[:, None, None, :]).all(-1).any(-1)
            blocked |= novel.any(1, keepdims=True) & ~novel
        chosen[:, k] = remaining[idx, (~blocked).argmax(1)]
    writers = authors[idx[:, None], chosen]
    chosen_x = design[idx[:, None], chosen]
    edits = intent[idx[:, None], chosen]
    return writers, chosen_x, np.concatenate([np.broadcast_to(worker[:, None, None], (n, 4, 1)), edits], 2)
