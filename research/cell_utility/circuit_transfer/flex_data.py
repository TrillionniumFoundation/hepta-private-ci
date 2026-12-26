"""Read-only six-query environments and complete-state supervision at training only."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import multiprocessing

import numpy as np

from flight_env import CABINS, PARTIES, Environment, Judge, split
from flight_study import searches
from teachers import NAMES, load, prepare, prefix, require, moments

DAYS = (20, 26)
DELTAS = (0, -1, 1)
LEVELS = (75, 100, 150, 200, 250, 300, 400)
INF = 1 << 30
ACTIONS = 6
STOP = 6
MASKS = np.arange(64, dtype=np.int64)
BITS = 1 << np.arange(ACTIONS, dtype=np.int64)
VISITED = (MASKS[:, None] & BITS) != 0


def requests(pairs):
    return [(*q, day, cabin, count) for pair in pairs
            for q, day, cabin, count in product((pair, pair[::-1]), DAYS, CABINS, PARTIES)]


def training(routes):
    def day(pair):
        return DAYS[sha256(("flex-v1/"+"/".join(pair)).encode()).digest()[0] % 2]
    return [(*p, day(p), c, n) for p, c, n in product(sorted(routes), CABINS, PARTIES)]


def query(task, i):
    require(0 <= i < ACTIONS, "action range")
    a, b, day, cabin, count = task
    return a, b, f"2024-05-{day+DELTAS[i//2]:02}", cabin, count


def observe(env, task, i):
    q = query(task, i)
    p = env.connection(q) if i % 2 else env.direct(q)[1]
    require(p is None or 0 < p < INF, "price")
    return INF if p is None else p


def input_row(airports, task):
    a, b, day, c, n = task
    require(a != b and a in airports and b in airports and len(airports) == 20 and
            c in CABINS and n in PARTIES and day in DAYS, "request shape")
    features = [k == v for v in (a, b) for k in airports]
    return features + [k == c for k in CABINS] + [n == 4, day == 26]


def snapshot(folder, cases):
    env, judge = Environment(folder), Judge(folder)
    labels, features = [], []
    for task in cases:
        features.append(input_row(env.airports, task))
        prices = [observe(env, task, j) for j in range(ACTIONS)]
        independent = [INF if p is None else p for j in (0, 2, 4)
                       for p in judge.solve(query(task, j))]
        require(independent == prices, "independent table mismatch")
        labels.append(prices)
    env.unchanged()
    return np.asarray(features, dtype=np.uint8), np.asarray(labels, dtype=np.int64), env.calls


def all_states(request, table):
    """Each row is a distinct observation mask. Unseen prices are removed first."""
    require(request.shape == (len(table), 45) and table.shape == (len(request), 6), "world")
    visible = np.where(VISITED[None, :, :], table[:, None, :], INF)
    best = visible.min(axis=2)
    available = visible < INF
    current = best < INF
    n = len(request)
    z = np.empty((n, 64, 65), dtype=np.uint8)
    z[:, :, :45] = request[:, None, :]
    z[:, :, 45:51] = VISITED
    z[:, :, 51:57] = available
    z[:, :, 57:64] = (best[:, :, None] >= LEVELS) & current[:, :, None]
    z[:, :, 64] = 1
    return z, best


def target(table, best):
    minimum = table.min(axis=1)
    candidates = (table == minimum[:, None])[:, None, :] & ~VISITED[None, :-1, :]
    answer = candidates.argmax(axis=2)
    stop = (minimum[:, None] == best[:, :-1]) & (minimum[:, None] < INF)
    require((stop | candidates.any(axis=2)).all(), "training label")
    answer[stop] = STOP
    return answer


def worker(folder, routes):
    req = training(routes)
    x, table, calls = snapshot(folder, req)
    z, best = all_states(x, table)
    data = z[:, :-1, :].reshape(-1, 65).astype(float)
    actions = target(table, best).ravel()
    y = np.eye(7)[actions]
    require(len(data) == 63*len(req) and np.isin(data, (0, 1)).all(), "features")
    stats = np.column_stack((data.T@data, data.T@y)).astype(np.int64)
    return stats, dict(count=len(req), calls=calls, labels=np.bincount(actions, minlength=7).tolist(),
                       rows=len(data), routes=len(routes))


def routes(folder):
    allowed = prepare(folder, "airline").blocks[0]
    by_source, exposed = {}, set()
    for n in NAMES:
        selected = set()
        for ep in load(folder, "airline", n)[1]:
            for q, seq in searches(ep).items():
                exposed.add(tuple(sorted(q[:2])))
                if (seq[0] == 0 and prefix.task_root("airline", ep["task_id"]) in allowed
                        and ep["reward_info"]["reward"] == 1):
                    selected.add(q[:2])
        by_source[n] = selected
    require([len(s) for s in by_source.values()] == [33, 31, 28, 31], "route manifest")
    by_source["dedup"] = set.union(*by_source.values())
    return by_source, exposed


def weights(stats):
    require(stats.shape == (65, 72) and stats[64, 64] <= 65536 and
            (stats >= 0).all() and (stats[:, :65].diagonal() == stats[:, 64]).all()
            and (stats[:, 65:].sum(axis=1) == stats[:, 64]).all(), "moments")
    w = moments.solve(stats[:, :65], stats[:, 65:])
    require(np.isfinite(w).all() and abs(w).max() <= 8, "model")
    return np.rint(w*prefix.Q).astype(np.int64)


def fit(folder):
    sets, exposed = routes(folder)
    with ProcessPoolExecutor(max_workers=4, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {name: pool.submit(worker, folder, routes) for name, routes in sets.items()}
        info = {name: task.result() for name, task in jobs.items()}
    cells = {1 << i: info[name][0] for i, name in enumerate(NAMES)}
    models = {mask: weights(sum(v for bit, v in cells.items() if mask & bit)) for mask in range(1, 16)}
    models[16] = sum(models[bit] for bit in cells)
    models[17] = weights(info["dedup"][0])
    env = Environment(folder)
    first, held = split(env.airports, exposed)
    require(len(first) == 44 and len(held) == 88, "panels")
    return models, first, held, {name: v[1] for name, v in info.items()}
