"""Exact finite switch tree for the V10 two-stage author, independently implemented."""
import os
for threadvar in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[threadvar] = "1"

from pathlib import Path

import numpy as np

ROOT = 131
CODES = np.array(np.unravel_index(np.arange(256), (4,)*4)).T
PHI = (np.eye(4)[CODES] - .25).reshape(256, 16)
DRAW = np.random.default_rng(110272).random((10, 2, 64, 256))


def demean(z, axis=-1):
    return z - z.mean(axis=axis, keepdims=True)


def solve(X, Y, rules, proposer):
    """One prior/teaching/decay combination per batch item, using past observations."""
    n, t, k, d = X.shape
    assert t > 0
    l, g, u, h = CODES[rules].T
    penalty = np.array([.001, .02, .25, 5.])[l]
    decay = np.array([1., .8, .5, 0.])[g]
    multiplier = np.array([0., .25, .55, 1.])[h]
    phi = demean(X, axis=2).reshape(n, t*k, d)
    y = demean(Y)
    response = y.copy()
    response[u == 1] = y[u == 1].clip(-1., 1.)
    response[u == 2] = np.tanh(y[u == 2])
    z = y[u == 3]
    response[u == 3] = np.sign(z[..., None] - z[..., None, :]).mean(axis=-1)
    wt = np.repeat(decay[:, None] ** np.arange(t-1, -1, -1), k, axis=1)[..., None]
    wt /= wt.sum(1, keepdims=True)
    xt = phi.swapaxes(1, 2)
    gram = xt @ (wt * phi)
    cross = (xt @ (wt * response.reshape(n, -1, 1)))[..., 0]
    prior = cross / (.2 + gram.diagonal(axis1=1, axis2=2)) if proposer else np.eye(d)[0]
    rhs = cross + (penalty * multiplier)[:, None] * prior
    lhs = gram + penalty[:, None, None] * np.eye(d)
    return np.linalg.solve(lhs, rhs[..., None])[..., 0]


def slate(parent, draw, size):
    order = np.where(np.arange(256) == parent[:, None], np.inf, draw)
    return np.argsort(order, axis=1)[:, :size]


def choices(R, gen, path, old, author, hist):
    """Output rows in mask order 0,1,2,3. Bit 0 is inherited proposer, bit 1 inherited judge."""
    n = len(old)
    past_x, past_y, credit_x, credit_y = hist
    td, wd = DRAW[gen, :, path]
    choices_a = slate(author, td, 32)
    choices_w = np.column_stack([old, slate(old, wd, 12)])
    choices_first = R[2*gen][choices_w]
    relative = demean(choices_first, axis=1)
    summary = np.stack([relative.mean(2)/.004, relative.std(2)/.02, (relative > 0).mean(2),
                        relative.min(2)/.04, relative.max(2)/.04], axis=-1)
    design = np.concatenate([summary, PHI[choices_w]], axis=2)
    proposals = []
    for own in (False, True):
        scores = np.zeros((n, 32))
        if gen:
            codes = author if own else np.full(n, ROOT)
            coeff = solve(credit_x, credit_y, codes, True)
            scores = (PHI[choices_a] @ coeff[..., None])[..., 0].round(11)
        pick = np.argsort(-scores, axis=1, kind="stable")[:, :3]
        proposals.append(np.column_stack([author, np.take_along_axis(choices_a, pick, axis=1)]))
    writers = np.stack(proposals * 2, axis=1)
    effective = writers.copy()
    effective[:, :2, 0] = ROOT
    # For each parent, fit each distinct judge only once. R[2*g+1] is still unseen.
    if gen:
        keys, indexes = np.unique((np.arange(n)[:, None, None] * 256 + effective).ravel(),
                                  return_inverse=True)
        indices, keys = np.divmod(keys, 256)
        fit = []
        for start in range(0, len(keys), 192):
            sl = slice(start, start+192)
            p = indices[sl]
            coef = solve(past_x[p], past_y[p], keys[sl], False)
            fit.append((design[p] @ coef[..., None])[..., 0].round(11).argmax(1))
        nominated = np.concatenate(fit)[indexes].reshape(n, 4, 4)
    else:
        nominated = np.broadcast_to(design[:, :, 0].round(11).argmax(1)[:, None, None], (n, 4, 4))
    offers = choices_w[np.arange(n)[:, None, None], nominated]
    second = R[2*gen+1][choices_w].mean(2).round(12)
    points = second[np.arange(n)[:, None, None], nominated]
    winners = points.argmax(2)
    index = np.arange(n)[:, None], np.arange(4), winners
    next_author = writers[index]
    next_worker = np.where(points[index] > second[:, :1], offers[index], old[:, None])
    report = np.concatenate([writers, offers, next_worker[..., None], next_author[..., None]], axis=2)
    return report, (design, demean(second)/.004, PHI[writers], demean(points)/.004)


def start():
    return (np.array([ROOT]), np.array([ROOT]),
            [np.empty(shape) for shape in [(1,0,13,21),(1,0,13),(1,0,4,16),(1,0,4)]])


def append(hist, fields, p, m):
    return [np.concatenate([z[p], (f[p] if i < 2 else f[p,m])[:, None]], axis=1)
            for i, (z, f) in enumerate(zip(hist, fields, strict=True))]


def replay(R, path, reference=None, logs=False):
    """Keep histories for distinct siblings. Expand terminal solutions to all schedules."""
    old, author, hist = start()
    states = np.array([0])
    all_actions, sizes = [], []
    for gen in range(10):
        out, additions = choices(R, gen, path, old, author, hist)
        if reference is not None:
            for k, (loc, m) in enumerate([(-1, 3), (0, 0), (-1, 2), (-1, 1), (-1, 0)]):
                assert np.array_equal(out[states[loc],m], reference[k, gen, path]), (
                    gen, path, k, out[states[loc],m], reference[k,gen,path])
        if gen < 2:
            assert np.all(out == out[:, :1])
        base = np.column_stack([np.repeat(np.arange(len(out)), 4), out.reshape(-1,10)])
        _, first, reverse = np.unique(base, axis=0, return_index=True, return_inverse=True)
        which = reverse.reshape(-1, 4)
        states = which[states].T.reshape(-1) if gen >= 2 else which[states,0]
        p, m = np.divmod(first, 4)
        old, author = out[p, m, -2:].T
        sizes.append(len(old))
        if gen >= 7:
            all_actions.append(np.tile(old[states], 4**(9-gen)).astype(np.uint8))
        if gen != 9:
            hist = append(hist, additions, p, m)
        if logs:
            print(gen+1,len(states),len(old))
    return np.stack(all_actions, axis=1), sizes


def serial(R, path, mask):
    """No merging, rebuild one history from the beginning."""
    old, author, hist = start()
    trace = []
    for gen in range(10):
        option = (mask >> (2*gen-4)) & 3 if gen >= 2 else 3
        output, fields = choices(R, gen, path, old, author, hist)
        trace.append(output[0, option])
        hist = append(hist, fields, np.array([0]), np.array([option]))
        old, author = output[:, option, -2:].T
    return np.array(trace)


if __name__ == "__main__":
    data = np.load(Path(__file__).with_name("v10_inputs.npz"))
    import time
    for i in [0,1,2,3]:
        start_time = time.perf_counter()
        all_actions, sizes = replay(data["bank"],i,data["trace"],True)
        print("time",time.perf_counter()-start_time)
