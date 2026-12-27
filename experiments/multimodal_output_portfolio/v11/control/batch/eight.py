"""Eight-request exact commitment and finite-scenario anticipation."""
import ctypes
import math
import os
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter_ns

import allocation as s
from allocation import p, q, g, A, B, np, WIDTH, ridge_predict

HALF = s.HALF_COST[:, None] + s.HALF_COST
ORDER = np.argsort(HALF.ravel(), kind="stable")
COST4, SPLIT = np.unique(HALF.ravel()[ORDER], return_index=True)
FEE = np.array([0, *WIDTH]) * 32
BASE = p.START + (np.arange(5) != 0) * (54*32 + 56*5) + FEE
assert np.all(BASE[A] + FEE[B] == p.COST)


@contextmanager
def compile_solver():
    src = Path(__file__).with_name("eight.cpp")
    with tempfile.TemporaryDirectory() as directory:
        lib = Path(directory) / "engine.so"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O3", "-fPIC", "-shared",
                        "-march=native", str(src), "-o", str(lib)], check=True)
        fun = ctypes.CDLL(str(lib)).eight
        ptr = lambda t: np.ctypeslib.ndpointer(dtype=t, flags="C_CONTIGUOUS")
        fun.argtypes = [ctypes.c_int, *(ptr(np.int32) for _ in range(3)),
                        *(ptr(np.float64) for _ in range(3)), ptr(np.int32), ptr(np.int32),
                        ptr(np.float64), ptr(np.int64)]
        fun.restype = ctypes.c_int
        yield fun


def solve(engine, scores, prices, shocks):
    n = len(scores)
    if scores.shape != (n, 8, 17) or prices.shape != (n,) or len(shocks) != 2:
        raise ValueError("expected whole octets")
    if any(x.shape != (48, 8, 17) for x in shocks):
        raise ValueError("expected 48 joint eight-request scenarios")
    if not all(np.isfinite(v).all() for v in (scores, *shocks)):
        raise ValueError("nonfinite forecasts")
    locked = np.empty((n, 8), np.int32)
    first = np.empty_like(locked)
    value = np.empty((n, 2), np.float64)
    stats = np.empty((n, 3), np.int64)
    code = engine(n, *(np.ascontiguousarray(v, np.int32) for v in (p.COST, A, prices)),
                  *(np.ascontiguousarray(v, np.float64) for v in (scores, *shocks)),
                  locked, first, value, stats)
    if code:
        raise ValueError("infeasible price")
    assert np.array_equal(p.COST[locked].sum(1), prices)
    return locked, first, value, stats


def convolution(scores, prices, maximize=True):
    """Independent 2+2+2+2 price frontier. No first-action grouping."""
    rows = scores.reshape(-1, 2, 17)
    pair = rows[:, 0, s.PAIRS[:, 0]] + rows[:, 1, s.PAIRS[:, 1]]
    reduce = np.maximum if maximize else np.minimum
    best = np.max if maximize else np.min
    couple = reduce.reduceat(pair[:, s.SORT], s.STARTS, axis=1).reshape(-1, 2, len(s.HALF_COST))
    four = couple[:, 0, :, None] + couple[:, 1, None, :]
    frontier = reduce.reduceat(four.reshape(len(four), -1)[:, ORDER], SPLIT,
                               axis=1).reshape(-1, 2, len(COST4))
    result = np.empty(len(prices))
    for i, price in enumerate(prices):
        rest = price - COST4
        valid = np.isin(rest, COST4)
        ids = np.searchsorted(COST4, rest[valid])
        result[i] = best(frontier[i, 0, valid] + frontier[i, 1, ids])
    return result


def complete(prices, first, pred):
    """Backward integer DP at fixed firsts. Units of 128 linear MAC."""
    n = len(prices)
    if first.shape != (n, 8) or pred.shape != (n, 8, 5):
        raise ValueError("invalid late inputs")
    balance = prices - BASE[first].sum(1)
    if np.any(balance < 0) or np.any(balance % 128):
        raise ValueError("incompatible late payment")
    budget = balance // 128
    width = int(budget.max()) + 1
    tail = np.full((n, width), -np.inf)
    tail[:, 0] = 0.
    back = np.full((8, n, width), -1, np.int8)
    for i in range(7, -1, -1):
        now = np.full_like(tail, -np.inf)
        for b, fee in enumerate(FEE // 128):
            if fee >= width:
                continue
            valid = q.IND[first[:, i], b] >= 0
            score = tail[:, :width-fee] + pred[:, i, b, None]
            changed = valid[:, None] & (score > now[:, fee:])
            np.copyto(now[:, fee:], score, where=changed)
            np.copyto(back[i, :, fee:], b, where=changed)
        tail = now
    rows = np.arange(n)
    if not np.isfinite(tail[rows, budget]).all():
        raise ValueError("no exact completion")
    out = np.empty_like(first)
    for i in range(8):
        b = back[i, rows, budget]
        assert np.all(b >= 0)
        out[:, i] = q.IND[first[:, i], b]
        budget -= FEE[b] // 128
    assert not np.any(budget) and np.all(out >= 0)
    assert np.array_equal(prices, p.COST[out].sum(1))
    return out


def stream(actors):
    batches = []
    for seed in q.SEEDS:
        rng = np.random.default_rng(seed)
        for key in np.unique(actors):
            rows = np.flatnonzero(actors == key)
            if len(rows) < 8:
                raise ValueError("each actor needs at least eight requests")
            repeated = np.tile(rng.permutation(rows), 8 // math.gcd(8, len(rows)))
            batches.append(repeated.reshape(-1, 8))
    return np.vstack(batches)


def fit(net, prep, train, dev):
    if min(train[0]) < 0 or max(train[0]) >= 48 or min(dev[0]) < 48 or max(dev[0]) >= 64:
        raise ValueError("actor boundaries")
    tr, val = p.sample(net, prep, train), p.sample(net, prep, dev)
    mid, x, _, _ = p.select(tr, val, False)
    late, z, _, _ = p.select(tr, val, True)
    rng = np.random.default_rng(110412)
    ids = tr[0]
    sample = np.array([rng.choice(np.flatnonzero(ids == k), 8, replace=False) for k in np.unique(ids)])
    early = np.c_[np.zeros(len(ids)), x]
    increment = early[:, 1:] - early[:, q.IND[A[1:], 0]]
    shocks = []
    for t in (z, tr[4]):
        delta = t.reshape(len(ids), 4, 5)[:, A[1:]-1, B[1:]] - increment
        raw = np.c_[np.zeros(len(ids)), delta][sample]
        shocks.append(raw - raw.mean(0))
    return dict(mid=mid, late=late, shocks=shocks)


def prepare(engine, net, prep, policy, words, audio, video):
    n = len(words)
    if n % 8 or audio.shape != (n, 12, 40) or video.shape != (n, 3, 10, 10):
        raise ValueError("planner sees only the middle prefix of each octet")
    before = perf_counter_ns()
    x, h, adapt, image, draft = q.start(net, prep, words, audio, video)
    pred = ridge_predict(x[:, p.MIDDLE], policy["mid"])
    scores = np.c_[np.zeros(n), pred].reshape(-1, 8, 17)
    begin = perf_counter_ns()
    prefix_ns = begin - before
    pair, fees = s.anchor(scores.reshape(-1, 4, 17))
    fixed4 = np.empty_like(pair)
    for fee in np.unique(fees):
        rows = np.flatnonzero(fees == fee)
        market = s.MARKET[int(fee)]
        values = s.total(scores.reshape(-1, 4, 17)[rows], market.paths)
        fixed4[rows] = market.paths[values.argmax(1)]
    price = fees.reshape(-1, 2).sum(1)
    assert np.all(price <= 640000)
    fixed, first, value, stats = solve(engine, scores, price, policy["shocks"])
    elapsed = perf_counter_ns() - begin
    proof = convolution(scores, price)
    error = float(abs(proof - value[:, 0]).max())
    assert error <= 1.e-12
    schedules = dict(A=pair.reshape(-1, 8), Q=fixed4.reshape(-1, 8), F=fixed)
    estimates = [np.take_along_axis(scores, idx[:, :, None], axis=2).sum((1, 2))
                 for idx in schedules.values()]
    assert np.all(estimates[0] <= estimates[1] + 1.e-12)
    assert np.all(estimates[1] <= estimates[2] + 1.e-12)
    assert np.max(abs(estimates[2] - proof)) < 1.e-12
    return dict(schedules=schedules, first=first, scores=scores, price=price,
                counts=stats, plan_ns=elapsed, error=error, prefix_ns=prefix_ns,
                cached=(h, adapt, image, draft, pred))


def deliver(net, prep, policy, info, arm, words, audio, video, cached=None, skip_committed_dp=False):
    n = len(words)
    if n % 8 or arm not in ("A", "Q", "F", "G", "H"):
        raise ValueError("invalid octet arm")
    if audio.shape != (n, 20, 40) or video.shape != (n, 5, 10, 10):
        raise ValueError("visible prefixes only")
    if cached is None:
        x, h, adapt, image, draft = q.start(net, prep, words, audio[:, :12], video[:, :3])
        scores = ridge_predict(x[:, p.MIDDLE], policy["mid"])
    else:
        h, adapt, image, draft, scores = cached
    assert np.array_equal(info["scores"].reshape(-1, 17)[:, 1:], scores)
    fixed = info["schedules"].get(arm, info["schedules"]["F"])
    first = (info["first"] if arm == "H" else A[fixed]).ravel()
    active = np.flatnonzero(first)
    output = [d.copy() for d in draft]
    mac = np.full(n, 2 * 54 * 32 + 32 * sum(WIDTH) + policy["mid"]["w"].size, int)

    def update(actions, hidden, im):
        for j, width in enumerate(WIDTH):
            local = actions[active] == j + 1
            if local.any():
                ids = active[local]
                output[j][ids] = g.raw(net, prep, hidden[local], im[local], j)
                mac[ids] += 32 * width

    predictions = np.zeros((n, 5))
    if len(active):
        update(first, h[active], image[active])
        z, hh, picture = q.finish(net, prep, np.asarray(words)[active], audio[active], video[active],
                                  h[active], adapt[active], [v[active] for v in draft])
        mac[active] += 54 * 32
        late = policy["late"]
        for a in range(1, 5):
            local = first[active] == a
            if local.any():
                cols = slice(5*(a-1), 5*a)
                model = dict(late, w=late["w"][:, cols], b=late["b"][cols])
                predictions[active[local]] = ridge_predict(z[local][:, p.LATE], model)
                mac[active[local]] += model["w"].size
    then = perf_counter_ns()
    post = None if (skip_committed_dp and arm in ("A", "Q", "F")) else complete(
        info["price"], first.reshape(-1, 8), predictions.reshape(-1, 8, 5))
    late_ns = perf_counter_ns() - then
    selected = post if arm in ("G", "H") else fixed
    assert np.array_equal(A[selected.ravel()], first)
    if len(active):
        update(B[selected.ravel()], hh, picture)
    for j in range(1, 4):
        output[j] = np.rint(output[j].clip(0., 1.) * 255.) / 255.
    assert np.array_equal(p.COST[selected.ravel()], mac)
    assert np.array_equal(info["price"], mac.reshape(-1, 8).sum(1))
    return output, selected, mac, late_ns

