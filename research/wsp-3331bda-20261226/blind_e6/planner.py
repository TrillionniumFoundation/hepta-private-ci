"""Blind E6 query ordering. No simulator, labels, damage coordinates, or teacher."""
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "numeric_e6"))
from storage import encode, decode, store, forward, np
from inverse import A, corrupt, lower_bound, Search

KIND, OBS = "bf16", "f32"
BUDGETS = (1, 2, 4, 8)
METHODS = ("random", "columns", "joint")
RATIOS = (-2., -1., -.5, .5, 1., 2.)


def aliases(x):
    """Ordered i<j, x_j = ratio * x_i, both columns excited."""
    enabled = (x != 0).any(axis=0)
    cols = np.flatnonzero(enabled)
    if not len(cols):
        return []
    z = x[:, cols]
    first = np.argmax(z != 0, axis=0)
    ratio = z[first] / z[first, np.arange(len(cols))][:, None]
    ii, jj = np.where(np.triu(np.isin(ratio, RATIOS), 1))
    match = (z[:, ii]*ratio[ii, jj] == z[:, jj]).all(0)
    return [(int(cols[i]), int(cols[j]), float(ratio[i, j]))
            for i, j in zip(ii[match], jj[match])]


def make_search(p, x):
    y, h, _ = forward(p, x, KIND)
    return Search(p, x, KIND, OBS, y, h, True)


def silent_subset(search, u, j, words):
    """Indices passing a complete calibration replay of one changed input weight."""
    keep = np.arange(len(u))
    order = np.argsort(-np.count_nonzero(search.x, axis=1), kind="stable")
    for row in order:
        if not len(keep):
            break
        value = search.changed(np.array([row]), u[keep], j[keep], words[keep])
        keep = keep[(value == search.y[row]).all((1, 2))]
    return keep


def nearest(q, signs):
    """Relaxed closest possible repair for an unknown injection of given sign."""
    if not np.isfinite(q).all() or np.any(abs(q) > 1):
        raise ValueError("out of range")
    start = np.full(q.shape, int(encode(-1.25, KIND)), dtype=np.int64)
    def edge(code):
        z = corrupt(decode(code, KIND), signs*A, KIND)
        return np.where(signs > 0, z > q, z >= q)
    edge_code = lower_bound(start, -start, edge) - (signs > 0)
    r = decode(edge_code, KIND)
    assert np.all((q-r)*signs > 0)
    return r


def silent_directions(p, x):
    u, j = np.indices(p["w1"].shape).reshape(2, -1)
    on = (x != 0).any(0)[j]
    u, j = np.tile(u[on], 2), np.tile(j[on], 2)
    signs = np.repeat([1, -1], len(u)//2)
    words = nearest(p["w1"][u, j], signs)
    keep = silent_subset(make_search(p, x), u, j, words)
    return tuple(a[keep] for a in (u, j, words, signs))


def signatures(p, x, pool):
    zero = pool[:, (x == 0).all(0)].T != 0
    pairs = aliases(x)
    contrast = np.array([pool[:, j] != a*pool[:, i] for i, j, a in pairs],
                        dtype=bool).reshape(-1, len(pool))
    u, j, words, signs = silent_directions(p, x)
    search = make_search(p, pool)
    replay = np.zeros((len(u), len(pool)), dtype=bool)
    for i in range(0, len(u), 64):
        ix = slice(i, i+64)
        z = search.changed(np.arange(len(pool)), u[ix], j[ix], words[ix])
        replay[ix] = (z != search.y).any(2)
    return [zero, contrast, replay]


def collapse(block):
    visible = block[block.any(1)]
    if not len(visible):
        return visible
    _, unique = np.unique(np.packbits(visible, axis=1), axis=0, return_index=True)
    return visible[unique]


def greedy(groups, order, budget):
    """Max weighted union coverage; integer weights avoid spurious tie changes."""
    blocks = [g for g in groups if len(g)]
    if not blocks:
        return order[:budget].copy()
    scale = math.lcm(*(len(m) for m in blocks))
    if scale*len(blocks) >= np.iinfo(np.int64).max:
        raise ValueError("unsupported number of independent event families")
    w = np.concatenate([np.full(len(m), scale//len(m), dtype=np.int64)
                        for m in blocks])
    support = np.vstack(blocks)
    chosen = []
    for _ in range(budget):
        score = w @ support
        score[chosen] = -1
        j = int(order[np.argmax(score[order])])
        chosen.append(j)
        w[support[:, j]] = 0
    return np.array(chosen)


def plan(p, calibration, pool, order):
    if len(order) != len(pool) or len(order) < max(BUDGETS) or not np.array_equal(
            np.sort(order), np.arange(len(pool))):
        raise ValueError("invalid permutation or insufficient pool")
    if not all(z.ndim == 2 and z.shape[1] == p["w1"].shape[1] and len(z) and
               np.isfinite(z).all() and np.max(abs(z)) <= 1 for z in (calibration, pool)):
        raise ValueError("invalid states")
    raw = signatures(p, store(calibration, KIND), store(pool, KIND))
    groups = [collapse(block) for block in raw]
    n = max(BUDGETS)
    choices = dict(random=order[:n].copy(), columns=greedy(groups[:1], order, n),
                   joint=greedy(groups, order, n))
    assert all(len(np.unique(r)) == n for r in choices.values())
    stats = {k+"_"+metric: value
             for k, a, b in zip(("zero", "alias", "word"), raw, groups)
             for metric, value in (("n", len(a)), ("unreachable", int((~a.any(1)).sum())),
                                    ("unique", len(b)))}
    return choices, stats
