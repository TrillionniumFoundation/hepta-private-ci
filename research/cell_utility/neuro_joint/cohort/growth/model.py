"""Profiles, tree ridge priors, and strictly lagged decisions from endpoint sufficient statistics."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

from .panels import ACTS, BLOCK, DISCOVER, SEED
from ..samples import check

HEIGHT, NODES, RANDOM, PENALTY = 3, 15, 8, .001
DEPTH = np.array([(i+1).bit_length()-1 for i in range(NODES)])
ARMS = ("growth", "static", "free", "permuted", "random_tree", "global", "local", "pure_root")
PRIMARY = ARMS[1:-1]


def moments(rows):
    """Sum one unit per dialogue, divided over its steps, including the sum of label squares."""
    x, y = [np.vstack(v) for v in zip(*rows, strict=True)]
    w = np.concatenate([np.full(len(a), 1./len(a)) for a, _ in rows])
    z = x.T*w
    return z@x, z@y, w@(y*y)


def adapted(g, b, centers, reg):
    """One factorization for all candidate models (stored as ..., input, output)."""
    d = g.shape[0]
    rhs = b+reg*centers
    f = cho_factor(g+reg*np.eye(d), check_finite=False)
    y = np.moveaxis(rhs, -2, 0)
    fit = cho_solve(f, y.reshape(d, -1), check_finite=False)
    return np.moveaxis(fit.reshape(y.shape), 0, -2)


def split_profile(p, idx):
    """Balanced binary partition by the squared-distance contrast of the most separated pair."""
    z = p[idx]
    dist = ((z[:, None]-z[None])**2).sum(axis=-1)
    i, j = np.triu_indices(len(idx), k=1)
    k = int(np.argmax(dist[i, j]))
    perm = idx[np.argsort(dist[:, i[k]] - dist[:, j[k]], kind="stable")]
    return perm[:len(perm)//2], perm[len(perm)//2:]


def grouping(p, perm=None):
    """Fixed tree shape. A random control permutes addresses before splitting in halves."""
    nodes = [np.arange(len(p)) if perm is None else np.asarray(perm)]
    for j in range(NODES//2):
        ids = nodes[j]
        if perm is None:
            a, b = split_profile(p, ids)
        else:
            a, b = ids[:len(ids)//2], ids[len(ids)//2:]
        nodes.extend([a, b])
    return nodes


def bank(g, b, groups, shared):
    """The only input from each provider is its local moments and the discovery assignment."""
    values = [shared]
    for j, indexes in enumerate(groups[1:], 1):
        values.append(adapted(g[indexes].sum(axis=0), b[indexes].sum(axis=0), values[(j-1)//2], 8.))
    return np.stack(values)


def build(train):
    profiles = np.stack([np.mean([y[:, :len(ACTS)].mean(axis=0) for _, y in group[:DISCOVER]], axis=0)
                         for group in train])
    g, b, _ = (np.stack(items) for items in zip(*(moments(group[DISCOVER:]) for group in train),
                                                 strict=True))
    shared = adapted(g.sum(axis=0), b.sum(axis=0), np.zeros_like(b[0]), .5)
    groups = [grouping(profiles)]
    groups.extend(grouping(profiles, np.random.default_rng([SEED, 1, j]).permutation(len(train)))
                  for j in range(RANDOM))
    models = np.stack([bank(g, b, nodes, shared) for nodes in groups])
    partition = np.stack([np.concatenate(nodes[-8:]) for nodes in groups])
    # Check a distributed regrouping against the central model, including all internal parents.
    stats = [None]*NODES
    for j in range(NODES-1, -1, -1):
        idx = groups[0][j]
        if j >= NODES//2:
            stats[j] = g[idx].sum(axis=0), b[idx].sum(axis=0)
        else:
            stats[j] = tuple(a+c for a, c in zip(stats[2*j+1], stats[2*j+2], strict=True))
    heads = []
    for j, (gram, rhs) in enumerate(stats):
        prior = heads[(j-1)//2] if j else np.zeros_like(rhs)
        heads.append(adapted(gram, rhs, prior, 8. if j else .5))
    error = float(np.max(np.abs(np.stack(heads)-models[0])))
    check(error < 1e-9, "regrouping drift")
    return models, partition, error


def energy(m, coef):
    """Mean per-action total squared loss across the dialogues represented by m."""
    g, b, yy = m
    z = coef[..., :len(ACTS)]
    d = g.shape[1]
    columns = np.moveaxis(z, -2, 0)
    applied = (g @ columns.reshape(d, -1)).reshape(columns.shape)
    values = np.moveaxis(applied, 0, -2)
    return ((z*(values-2*b[:, :len(ACTS)])).sum(axis=-2) + yy[:len(ACTS)]).mean(axis=-1)


def neighbors(node):
    dest = [node]
    if node:
        dest.append((node-1)//2)
    if DEPTH[node] < HEIGHT:
        dest.extend([2*node+1, 2*node+2])
    return np.array(sorted(dest))


def change(node, objective):
    candidates = neighbors(int(node))
    best = candidates[np.argmin(objective[candidates])]
    return int(best if objective[best] < objective[node] else node)


def decide(costs):
    """Input is realized mean losses of all candidates by support block and tree."""
    totals = np.zeros_like(costs[0])
    # Two extra columns store static and free for the learned tree.
    steps = [np.zeros(len(totals)+2, dtype=int)]
    for j, row in enumerate(costs):
        totals += row
        obj = totals/(j+1) + PENALTY*DEPTH
        move = [change(k, v) for k, v in zip(steps[-1][:-2], obj, strict=True)]
        best = int(np.argmin(obj[0]))
        steps.append(np.array([*move, steps[-1][-2] if j else best, best]))
    return np.array(steps)


def sequence(rows, block_ids, models):
    """Decide after the block, use the resulting decision only on a later block."""
    previous = models
    losses, train_g, train_b = [], 0., 0.
    for j, group in enumerate(block_ids):
        stat = moments([rows[i] for i in group])
        losses.append(energy(stat, previous)/len(group))
        train_g = train_g+stat[0]
        train_b = train_b+stat[1]
        if j+1 < len(block_ids):
            previous = adapted(train_g, train_b, models, 4.)
    losses = np.stack(losses)
    return decide(losses), losses


def final_heads(rows, models):
    """All orders finish on identical support. Use one canonical accumulation for frozen heads."""
    g, b, _ = moments(rows)
    neutral = np.zeros_like(b)
    neutral[-1] = .5
    return adapted(g, b, models, 4.), adapted(g, b, neutral, 4.)


def reassignment(routes):
    """Conditional permutation probabilities among paths ending at the same depth."""
    depth = DEPTH[routes]
    counts = np.eye(NODES)[routes]
    weights = np.zeros_like(counts)
    for j in range(HEIGHT+1):
        mask = depth == j
        if mask.any():
            weights[mask] = counts[mask].mean(axis=0)
    check(np.allclose(weights.sum(axis=0), counts.sum(axis=0)), "path count conservation")
    return weights


def support_losses(costs, paths):
    """Prequential losses per block. Reassignment is a frozen-path intervention only."""
    n = len(costs)
    ix = np.arange(n)
    return dict(growth=costs[ix, 0, paths[:-1, 0]], static=costs[ix, 0, paths[:-1, -2]],
                free=costs[ix, 0, paths[:-1, -1]], global_root=costs[:, 0, 0],
                random_tree=costs[ix[:, None], np.arange(1, costs.shape[1]), paths[:-1, 1:-2]].mean(axis=1))


def actions(costs, paths):
    """Return growth, pruning, staying, immediate reversals and realized next-block effects."""
    ids = paths[:, 0]
    delta = np.diff(DEPTH[ids])
    check((np.abs(delta) <= 1).all(), "one level")
    old = costs[np.arange(1, len(costs)), 0, ids[:-2]]
    new = costs[np.arange(1, len(costs)), 0, ids[1:-1]]
    objective = costs[:, 0].cumsum(axis=0)/np.arange(1, len(costs)+1)[:, None]+PENALTY*DEPTH
    ix = np.arange(len(costs))
    gain = objective[ix, ids[:-1]]-objective[ix, ids[1:]]
    check((gain >= 0).all() and np.array_equal(gain > 0, delta != 0), "strict move")
    out = dict(reversal=(ids[2:] == ids[:-2]) & (delta[:-1] != 0),
               turn=(delta[:-1] < 0) & (delta[1:] > 0) & (ids[2:] != ids[:-2]),
               degree=DEPTH[ids[1:]])
    for name, cond in (("grow", delta == 1), ("prune", delta == -1), ("stay", delta == 0)):
        out[name] = cond
        out[name+"_estimated"] = gain*cond
        out[name+"_realized"] = (old-new)*cond[:-1]
    return out
