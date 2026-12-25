"""A four-date Snell envelope on a trained finite book. The exogenous expiry is private."""
import sys
import json
from pathlib import Path
import time

from tree_policy import (np, torch, Law, Book, DESIGN, K, BASE, require, data, initialize, read,
                         check_sources, digest, utility, inverse, indices, codebook)
from tree_policy_eval import lookup
from tree_safe_eval import transfer
from native_prefix import Decide, collapse

ARMS = ("on", "first", "calendar", "adaptive", "fraction", "joint")


def snell(op, law, good, y, joint):
    v = possible = None
    decisions = [None]*3
    for t in reversed(range(4)):
        g = law.tree.raw[t]
        b = law.beta[t]
        width = min(5**(t+1), K)
        step = K//width
        now = law.means(utility(y[::step, :, t], b[g]), t)
        ok = np.logical_and.reduce(good[::step, law.leaf[law.at[t]], :t+1], axis=2)
        if t == 3:
            v = inverse(now, b)
            possible = ok
            continue
        kids = law.tree.raw[t+1]
        fair = law.means(utility(v, b[law.parent[t]])[:, kids], t)
        hold = (now+(3-t)*fair)/(4.-t)
        safe = law.means((~possible[:, kids]).astype(float), t) == 0.
        if not joint:
            ok &= (np.arange(width)%5 == 4)[:, None]
        score = np.zeros((*now.shape, 5))
        mask = np.zeros_like(score, bool)
        score[..., 0], score[..., 1] = now, hold
        mask[..., 0], mask[..., 1] = ok, ok & safe
        choice, best, allowed = op.select(score, mask)
        pick, val, possible = collapse(op, inverse(best, b)[None], allowed)
        v = val[0]
        decisions[t] = (pick[0], choice)
    require(possible.all(), "root")
    # Canonicalize the unused suffix to a zero displacement reset after voluntary stop.
    plan, stop = [], []
    prior = np.zeros(len(law.size[0]), np.int64)
    live = np.ones_like(prior, bool)
    for t, (action, choice) in enumerate(decisions):
        h = np.arange(len(prior))
        q = np.where(live, action[prior, h], 0 if joint else 4)
        row = prior*5+q
        end = live & (choice[row, h] == 0)
        plan.append(q.tolist())
        stop.append(end.astype(int).tolist())
        prior = row[law.parent[t]]
        live = (live & ~end)[law.parent[t]]
    root = float(inverse(utility(v[0], BASE)@law.root, BASE))
    return dict(choices=plan, stop=stop, value=root)


def expiry(plan, law):
    dates = np.full(len(law.size[-1]), 3)
    for t in (2, 1, 0):
        end = np.asarray(plan["stop"][t], bool)[law.tree.raw[t][law.tree.first]]
        dates[end] = t
    return dates


def price(law, y, stop, w):
    # Explicit conditional sums under the natural disintegration of observation weights.
    old = None
    for t in reversed(range(4)):
        g = law.tree.raw[t]
        b = law.beta[t]
        obs = utility(y[:, t], b[g])
        if old is not None:
            continuation = (obs+(3.-t)*utility(old, b[g]))/(4.-t)
            obs = np.where(np.asarray(stop[t], bool)[g], obs, continuation)
        total = np.bincount(g, weights=w)
        m = np.divide(np.bincount(g, weights=w*obs), total, out=np.zeros_like(total), where=total > 0.)
        old = inverse(m, b)[g]
    return float(inverse(w@utility(old, BASE), BASE))


def metrics(book, plan, w, initial=False):
    law = book.law
    ix = indices(plan["choices"], law)
    end = expiry(plan, law)
    stop = end[law.leaf]
    days = np.minimum(np.arange(4)[None], stop[:, None])
    where = (np.arange(law.n)[:, None], days)
    cap = book.cap[ix, np.arange(len(ix))]
    require((cap >= 0).all(), "legal suffix")
    r, e, fees, qty = book.rewards(cap[None])
    y, errors = r[0], e[0]
    root = price(law, y, plan["stop"], w)
    if initial and "value" in plan:
        require(abs(plan["value"]-root) < 2.e-12, "backward replay")
    cost = fees[where].mean(1)
    volume = qty[0].cumsum(1)[where].mean(1)
    full = y[where].mean(1)
    raw = errors[where].mean(1)
    report = dict(ce=root, mean=float(w@full), cost=float(w@cost), heads=(w@raw).tolist(),
                  holdings=(w@volume).tolist(), voluntary=np.bincount(stop, minlength=4).tolist(),
                  delivered=np.bincount(days.ravel(), minlength=4).tolist(),
                  reads=float(w@(days+1.).mean(1)), changed=float(w@(stop < 3)))
    return report, y


def fixed(law, date):
    return dict(choices=[[4]*n for n in law.tree.width[:3]],
                stop=[[int(t == date)]*n for t, n in enumerate(law.tree.width[:3])])


def switch(plan, ids):
    return {k:transfer(plan[k], ids) for k in ("choices", "stop")}


def choose(book, op, reference):
    law = book.law
    w = np.full(law.n, 1./law.n)
    y = book.all_rewards()
    calendar = [fixed(law, k) for k in range(4)]
    roots = [price(law, y[-1], p["stop"], w) for p in calendar]
    best = int(np.argmax(roots))
    adaptive = snell(op, law, book.good, y, False)
    joint = snell(op, law, book.good, y, True)
    fraction = dict(choices=reference["choices"], value=reference["value"], stop=calendar[-1]["stop"])
    cases = dict(zip(ARMS, [calendar[3], calendar[0], calendar[best], adaptive, fraction, joint], strict=True))
    rows = {k:metrics(book, plan, w, True)[0] for k, plan in cases.items()}
    require(rows["joint"]["ce"]+2.e-12 >= max(rows[k]["ce"] for k in ARMS)
            and rows["adaptive"]["ce"]+2.e-12 >= max(roots), "training dominance")
    return cases, rows, best, roots


def encode(plan):
    return ["".join(str(a+5*z) for a, z in zip(x, y, strict=True)) for x, y in
            zip(plan["choices"], plan["stop"], strict=True)]


def decode(strings):
    require(len(strings) == 3 and all(s.isascii() and s.isdecimal() for s in strings), "public policy")
    return dict(choices=[[int(v)%5 for v in s] for s in strings],
                stop=[[int(v)//5 for v in s] for s in strings])


@torch.no_grad()
def fit(path):
    start = time.monotonic()
    op = Decide(path)
    net, panel, _ = initialize(False)
    law = Law(panel.tree)
    book = Book(net, panel, law)
    ref = read("tree-policy-plans.json")
    check_sources(ref)
    require(ref["codes"] == codebook(panel), "matching")
    reports = []
    for i in range(len(DESIGN)):
        book.select(i)
        cases, rows, k, frozen = choose(book, op, ref["plans"][i]["recursive"])
        for key, old in (("on", "on"), ("fraction", "recursive")):
            check = ref["reports"][i]["rows"][old]["metrics"]
            require(abs(rows[key]["ce"]-check[3]) < 2.e-12 and abs(rows[key]["cost"]-check[4]) < 2.e-12,
                    "fixed expiry parity")
        signatures = {key:encode(item) for key, item in cases.items()}
        require(all(decode(x) == {a:cases[key][a] for a in ("choices", "stop")}
                    for key, x in signatures.items()), "encode")
        reports.append(dict(actions=signatures, metrics=rows, date=k, roots=frozen))
        print(i, k, round(time.monotonic()-start, 2), rows["joint"]["ce"], flush=True)
    names = ["TREE_EXIT.md", "tree_exit.py", "tree_policy.py", "tree_policy_eval.py", "native_prefix.py",
             "tree_safe_eval.py", "tree-policy-plans.json", "decision-build.json"]
    result = dict(sources={k:digest(k) for k in names}, codes=codebook(panel), n=law.n, models=reports,
                  elapsed=time.monotonic()-start, image=digest(path), native=op.report())
    with Path("tree-exit-plans.json").open("x") as f:
        json.dump(result, f, sort_keys=True, allow_nan=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    fit(Path(sys.argv[1]))
