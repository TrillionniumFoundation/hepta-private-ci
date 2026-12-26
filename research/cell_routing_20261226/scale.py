"""Account permutations, exact pair interactions and sample weighting on fixed inputs."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from compact import D, RIDGE, q24
from pointer_eval import frozen
from pointer_fit import design, moments
from prefix import HERE, require
from retail_pointer import contexts, episodes, reference, split, train_data

N = 30
BLOCKS = 8
REPEATS = N*BLOCKS
ALL = (1 << N)-1


def schedules(fold):
    rng = np.random.default_rng(528100+fold)
    orders = []
    for _ in range(BLOCKS):
        cycle = rng.permutation(N).tolist()
        for start in range(N):
            orders.append(cycle[start:]+cycle[:start])
    for col in zip(*orders, strict=True):
        require(Counter(col) == Counter({i:BLOCKS for i in range(N)}), "position counts")
    return orders


def pairs():
    return list(combinations(range(N), 2))


def masks(orders):
    nodes = {0, ALL}
    nodes.update(1 << i for i in range(N))
    nodes.update(ALL ^ (1 << i) for i in range(N))
    nodes.update((1 << i) | (1 << j) for i, j in pairs())
    paths = []
    for order in orders:
        p = [0]
        for i in order:
            p.append(p[-1] | (1 << i))
        require(len(set(p)) == N+1 and p[-1] == ALL, "full permutation")
        nodes.update(p)
        paths.append(p)
    return sorted(nodes), paths


def counts(owners, training):
    local = []
    sizes = []
    for u in owners:
        x, y = design(training[u], True)
        require(len(x) > 0, "empty sender")
        local.append(moments(x, y))
        sizes.append(len(x))
    return np.stack(local), np.array(sizes)


def fit_batch(keys, local, sizes, balanced):
    active = ((np.asarray(keys, dtype=np.int64)[:, None] >> np.arange(N)) & 1)
    if balanced:
        count = active.sum(axis=1)
        coefs = active.astype(float)/sizes[None, :]
        coefs *= ((active@sizes)/np.maximum(count, 1))[:, None]
        require(np.allclose(coefs@sizes, active@sizes, atol=1e-8, rtol=0), "weight mass")
    else:
        coefs = active.astype(float)
    m = (coefs @ local.reshape(N, -1)).reshape(-1, D, D+1)
    if not balanced:
        require(np.array_equal(m, m.astype(np.int64)), "integer totals")
    w = np.linalg.solve(m[:, :, :D]+RIDGE*np.eye(D), m[:, :, D:])
    return q24(w[:, :, 0])


def evaluations(tau, orders, owners, goals):
    out = defaultdict(list)
    for e in episodes(tau, 3):
        k = e["task_id"]
        if k not in goals:
            continue
        seen = list(contexts(e, orders))
        require(all(orders[c.order]["user_id"] == owners[k] for c in seen), "wrong owner")
        out[owners[k]].append((goals[k], seen))
    return out


def score_batch(held, test, weights):
    """Score all rosters before checking goals. Only category membership affects the score."""
    owner_hits = []
    owner_all = []
    for user in held:
        hits = np.zeros(len(weights), dtype=np.int64)
        full = hits.copy()
        for goal, seen in test[user]:
            solved = np.zeros(len(weights), dtype=np.int64)
            complete = True
            for c in seen:
                choices = (weights @ c.x.T).argmax(axis=1)
                wanted = goal.get(c.order, ())
                member = np.array([p in wanted for p in c.products])
                solved += member[choices]
                complete &= len(wanted) <= 1
            hits += solved == len(goal)
            full += (solved == len(goal)) & complete
        owner_hits.append(hits)
        owner_all.append(full)
    return np.column_stack([*owner_hits, *owner_all])


def delta_summary(values):
    z = list(map(int, values))
    return dict(positive=sum(v > 0 for v in z), negative=sum(v < 0 for v in z),
                zero=sum(v == 0 for v in z), minimum=min(z), maximum=max(z), net=sum(z))


def process(nodes, paths, orders, score):
    value = {k:int(v[:6].sum()) for k, v in score.items()}
    start = value[0]
    alone = [value[1 << i] for i in range(N)]
    left = [value[ALL]-value[ALL ^ (1 << i)] for i in range(N)]
    two = [value[(1 << i) | (1 << j)] for i, j in pairs()]
    interaction = [s-alone[i]-alone[j]+start for s,(i,j) in zip(two, pairs(), strict=True)]
    added = [s-alone[k] for s, ij in zip(two, pairs(), strict=True) for k in ij]
    owner_delta = np.zeros(N, dtype=np.int64)
    matrix = np.array([[score[k] for k in path] for path in paths], dtype=np.int64)
    hits = matrix[:, :, :6].sum(axis=2)
    step = np.diff(hits, axis=1)
    for sequence, marginal in zip(orders, step, strict=True):
        owner_delta[sequence] += marginal
    require(np.all(step.sum(axis=1) == value[ALL]-start) and
            int(owner_delta.sum()) == REPEATS*(value[ALL]-start), "telescoping")
    facts = dict(unique=len(nodes), empty=start, full=value[ALL], full_by_owner=score[ALL].tolist(),
                 sizes1=alone, pair_sum=sum(two), pair_gain=delta_summary(added),
                 pair_interaction=delta_summary(interaction),
                 pair_table=two, last=left, order_sum=owner_delta.tolist(),
                 path_decreases=int(np.sum(np.any(step < 0, axis=1))))
    return facts, matrix


def tallies(panels, den):
    joint = np.concatenate(panels, axis=2).reshape(REPEATS, N+1, 6, 12)
    hits = joint[:, :, :, :6].reshape(REPEATS, N+1, 36)
    complete = joint[:, :, :, 6:].sum(axis=(2,3))
    pos = hits.sum(axis=2)
    delta = np.diff(pos, axis=1)
    out = []
    for k in range(N+1):
        total = hits[:, k].sum(axis=0)
        macro = sum(F(int(t), int(n)) for t,n in zip(total, den, strict=True))/(36*REPEATS)
        row = dict(k=k, hit_sum=int(pos[:, k].sum()), complete_sum=int(complete[:, k].sum()),
                   account_equal=str(macro), minimum=int(pos[:, k].min()), maximum=int(pos[:, k].max()))
        if k:
            row["increments"] = delta_summary(delta[:, k-1])
        out.append(row)
    return out, delta_summary(delta.ravel())


def main(tau, retail, folder):
    orders, _, owners, goals = reference(retail)
    data = train_data(tau, orders, owners)
    test = evaluations(tau, orders, owners, goals)
    models = frozen(folder)
    den = []
    groups = {k: [] for k in ("pairs", "equal")}
    matrices = {k: [] for k in groups}
    for fold in range(6):
        active, held = split(owners, fold)
        den.extend(len(test[u]) for u in held)
        local, sizes = counts(active, data)
        permutations = schedules(fold)
        nodes, paths = masks(permutations)
        for mode in groups:
            scores = {}
            for j in range(0, len(nodes), 128):
                block = nodes[j:j+128]
                w = fit_batch(block, local, sizes, mode == "equal")
                if ALL in block and mode == "pairs":
                    require(np.array_equal(w[block.index(ALL)], models[fold]["rank30"].ravel()),
                            "full-model replay")
                values = score_batch(held, test, w)
                scores.update(zip(block, values, strict=True))
            fact, mat = process(nodes, paths, permutations, scores)
            groups[mode].append(fact)
            matrices[mode].append(mat)
    require(sum(den) == 284 and len(den) == 36, "panel")
    out = dict(denominators=den, permutations=REPEATS, blocks=BLOCKS,
               code={f:sha256((HERE/f).read_bytes()).hexdigest() for f in (
                   "SCALE_PLAN.md", "scale.py", "pointer_lock.json", "pointer_eval.py")})
    for mode in groups:
        curve, change = tallies(matrices[mode], den)
        if mode == "pairs":
            require(curve[0]["hit_sum"] == 114*REPEATS and
                    curve[-1]["hit_sum"] == 192*REPEATS and
                    curve[-1]["complete_sum"] == 139*REPEATS, "endpoint")
        out[mode] = dict(curve=curve, changes=change, folds=groups[mode])
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
