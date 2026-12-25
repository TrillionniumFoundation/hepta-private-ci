"""A paired lower game for changes in nested utility. All decisions fit on the training law."""
from tree_policy import (np, torch, K, GRID, BASE, DESIGN, CENTER, WIDTH, Book, Law, time,
                         indices, codebook, initialize, utility, read, digest, dump, Path,
                         check_sources, require, itertools)

MODELS = [(kind, rho) for kind in ("empirical", "unknown")
          for rho in (0., 1./512., 1./32., .25, 1.) if kind == "empirical" or rho]
HIGH = (1.-CENTER)/np.hypot(1.-CENTER, WIDTH)
ALPHA = 63./64.
RATIO = 4001.


def bounds(parent, child):
    # For a,b in (0,1), derivative wrt U_b(x) of U_a(x).
    l = (1.+parent)/(1.+child)
    h = (1.-parent*HIGH)/(1.-child*HIGH)
    return np.minimum(l, h), np.maximum(l, h)


def lower(value, parent, child):
    a, b = bounds(parent, child)
    return np.where(value >= 0., a, b)*value


def text_upper(q, base):
    # q, base are proposed and reference fractions by purchase date.
    # Each expiry sees only terms up to that date. The ratio of two
    # affine-positive mixtures attains its maximum at a vertex of the box.
    worst = []
    for t in range(1, 5):
        corners = np.asarray(list(itertools.product((0., RATIO), repeat=t)))
        weights = (corners-1.).T*ALPHA
        num = 1.+base[..., :t]@weights
        den = 1.+q[..., :t]@weights
        require(den.min() > .015 and num.min() > .015, "support")
        worst.append(np.log(np.max(num/den, axis=-1)))
    return np.stack(worst, axis=-1)


def penalty(q, ref, delta, start, scale, b):
    # Utility at the new book minus utility at the all-on book.
    upper = text_upper(q[..., 0], ref[..., 0])/scale[0]
    x, y = [start+(v[..., 1:]*delta).cumsum(-2) for v in (q, ref)]
    physical = np.maximum((x-y)*(x+y), (x-y)*(x+y-2.))/scale[1:]
    loss = np.concatenate((upper[..., None], physical), -1)
    harm = loss.sum(-1)/8.+loss.max(-1)/2.
    # Convert the return lower bound to a lower bound in node utility.
    return np.where(harm >= 0., -(1.+b)*harm, -(1.-b*HIGH)*harm)


def transform_delta(y, law):
    bit = np.stack([b[g] for b, g in zip(law.beta, law.tree.raw)], 1)
    z = utility(y, bit)
    return z-z[-1:]


def conditional_data(book, dt):
    law = book.law
    ok = np.logical_and.accumulate(book.good, axis=2)
    qty = np.where(ok[..., None], book.cap, 0)/book.ord
    b = np.stack([c[g[law.tree.first]] for c, g in zip(law.beta, law.tree.raw)], 1)
    out = penalty(qty, qty[-1:], book.delta, book.init, book.scale, b)
    require((out[-1] == 0.).all() and np.isfinite(out).all(), "baseline")
    day = []
    worst = 0.
    for t in range(4):
        step = K//min(K, 5**(t+1))
        at = law.leaf[law.at[t]]
        feasible = book.good[::step, at, t]
        external = out[::step, at, t]
        val = dt[::step, :, t]
        g = law.tree.raw[t]
        eligible = ok[::step, at, t]
        bad = external[:, g]-val
        worst = max(worst, float(np.max(bad, where=eligible[:, g], initial=0.)))
        # All actual data used in the comparison must meet the lower bound.
        # Earlier invalid prefixes have no incoming path in the final tree.
        require(worst < 3.e-12, "unseen penalty")
        t1 = min(t+1, 3)
        pair = np.minimum.reduceat(val[:, law.idx[t1]], law.head[t1], axis=1)
        day.append((feasible, law.means(val, t), pair, external))
    return day, worst


def grouped(x, parent, weights, counts, minimum=False):
    k = np.argsort(parent, kind="stable")
    starts = np.r_[0, np.bincount(parent).cumsum()[:-1]]
    if minimum:
        return np.minimum.reduceat(x[..., k], starts, axis=-1)
    return np.add.reduceat((x*weights)[..., k], starts, axis=-1)/counts


def paired_solve(law, day, modes=MODELS):
    h = len(modes)
    rho = np.array([v for _, v in modes])
    unknown = np.array([k == "unknown" for k, _ in modes])
    policy = [None]*3
    v = viable = None
    for t in reversed(range(4)):
        ok, mean, pair, ext = day[t]
        if t == 3:
            nominal, worst, outer = mean[None], pair[None], ext[None]
            eligible = ok.copy()
        else:
            p = law.parent[t]
            k = (3-t)*lower(v, law.beta[t][p], law.beta[t+1])
            def group(z, minimum=True):
                return grouped(z, p, law.size[t+1], law.size[t], minimum)
            nominal = mean+group(k, False)
            worst = group(pair+k)
            outer = ext+group(k)
            eligible = ok & group(viable)
        stress = np.where(unknown[:, None, None], outer, worst)
        a = (nominal+rho[:, None, None]*(stress-nominal))/(4-t)
        require(np.isfinite(a).all(), "tree")
        if t == 3:
            v, viable = a, eligible
        else:
            candidates = np.where(eligible, a, -np.inf).reshape(h, -1, 5, a.shape[-1])
            viable = eligible.reshape(-1, 5, a.shape[-1]).any(1)
            policy[t] = candidates.argmax(2)
            v = np.where(viable, candidates.max(2), 0.)
    require(viable.all(), "continuation")
    root = lower(v[:, 0], BASE, law.beta[0])
    mu = root@law.root
    value = mu+rho*(root.min(-1)-mu)
    # The unmodified strategy has identical returns under every paired law.
    require(value.min() >= -1.e-12 and np.isfinite(value).all(), "guarantee")
    choices = [[] for _ in modes]
    prior = np.zeros((h, len(law.size[0])), np.int64)
    for t in range(3):
        act = np.take_along_axis(policy[t], prior[:, None], axis=1)[:, 0]
        for j, a in enumerate(act):
            choices[j].append(a.tolist())
        prior = (5*prior+act)[:, law.parent[t]]
    return [dict(kind=mode, rho=f, choices=c, lower=float(a), ce_floor=float(a/(1.+BASE)))
            for (mode, f), c, a in zip(modes, choices, value, strict=True)]


def reprice(law, day, actions, mode, rho):
    # Independent scalar traversal of the chosen rows, one node at a time.
    path = np.zeros(len(law.size[0]), np.int64)
    previous = []
    for t, act in enumerate(actions):
        current = 5*path+np.asarray(act)
        previous.append(current)
        path = current[law.parent[t]]
    previous.append(path)
    old = None
    for t in reversed(range(4)):
        val = []
        for j, i in enumerate(previous[t]):
            ok, mean, pair, ext = day[t]
            require(ok[i, j], "legal policy")
            if old is None:
                avg, bad = mean[i, j], (pair if mode == "empirical" else ext)[i, j]
            else:
                next_nodes = np.flatnonzero(law.parent[t] == j)
                scores = (3-t)*lower(old[next_nodes], law.beta[t][j], law.beta[t+1][next_nodes])
                avg = mean[i, j]+np.average(scores, weights=law.size[t+1][next_nodes])
                bad = np.min(scores+(pair[i, next_nodes] if mode == "empirical" else ext[i, j]))
            val.append(((1.-rho)*avg+rho*bad)/(4.-t))
        old = np.array(val)
    gain = lower(old, BASE, law.beta[0])
    return (1.-rho)*(gain@law.root)+rho*gain.min()


def compare(book, plan, baseline):
    law = book.law
    q = indices(plan, law)
    record = book.replay(q, plan)
    k = record["metrics"][3]
    ref = baseline["metrics"][3]
    change = utility(k, BASE)-utility(ref, BASE)
    z = book.cap[q, np.arange(len(q))]
    changed = np.any(z != book.on[book.i], axis=(1, 2))
    days = np.any(z != book.on[book.i], axis=2)
    require(record["metrics"][4] == baseline["metrics"][4] and
            record["metrics"][9:] == baseline["metrics"][9:], "margins")
    return dict(**record, utility_change=float(change), gain=k-ref,
                altered=int(changed[law.leaf].sum()), dates=days[law.leaf].sum(0).tolist())


@torch.no_grad()
def fit():
    begin = time.monotonic()
    net, panel, ref = initialize(False)
    law = Law(panel.tree)
    book = Book(net, panel, law)
    old = read("tree-policy-plans.json")
    check_sources(old)
    require(old["codes"] == codebook(panel), "same tree")
    models = []
    for i in range(len(DESIGN)):
        book.select(i)
        data, slack = conditional_data(book, transform_delta(book.all_rewards(), law))
        plans = paired_solve(law, data)
        baseline = old["reports"][i]["rows"]["on"]
        require(baseline == book.replay(124), "same baseline")
        for p in plans:
            p["price"] = compare(book, p["choices"], baseline)
            chk = reprice(law, data, p["choices"], p["kind"], p["rho"])
            p["residual"] = float(abs(chk-p["lower"]))
            require(p["residual"] < 3.e-12 and p["price"]["utility_change"] >= p["lower"]-3.e-12
                    and p["price"]["gain"] >= p["ce_floor"]-3.e-12, "root")
        models.append(dict(plans=plans, penalty_error=slack))
        print(i, round(time.monotonic()-begin, 3), [round(p["lower"], 7) for p in plans], flush=True)
    file = Path("tree-safe-plans.json")
    require(not file.exists(), "new")
    sources = ["TREE_SAFE.md", "tree_safe.py", "tree_policy.py", "tree-policy-plans.json"]
    dump(file, dict(sources={k:digest(k) for k in sources}, codes=old["codes"], models=models,
                    n=law.n, seconds=time.monotonic()-begin))


if __name__ == "__main__":
    fit()
