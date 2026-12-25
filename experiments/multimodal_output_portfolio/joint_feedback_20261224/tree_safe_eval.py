"""Revalue all paired policies once. Decompose transfer at a fixed network and policy."""
import json

from tree_safe import (np, torch, BASE, DESIGN, Book, Law, time, indices, codebook, initialize,
                       utility, read, digest, dump, Path, check_sources, require, compare, MODELS)
from tree_policy_eval import lookup
from tree_policy import inverse


def codes(panel):
    c = codebook(panel)
    group = panel.tree.raw[2][panel.tree.first]
    bit = panel.tree.bits[3].numpy().astype(np.int64)
    color = (panel.features.numpy()[:, 3, 4:8] @ [1, 2, 4, 8]).astype(np.int64)
    return c+[(32*np.asarray(c[-1])[group]+2*color+bit).tolist()]


def transports(a, b, ids):
    weights, stats = [], []
    for t, matched in enumerate(ids):
        pt = a.size[t]/a.n
        pd = np.zeros_like(pt)
        pd[matched] = b.size[t]/b.n
        ix = a.tree.raw[t]
        w = (pd/pt)[ix]/a.n
        require(abs(w.sum()-1.) < 1.e-13 and (w >= 0.).all() and np.max(
            abs(np.bincount(ix, weights=w)-pd)) < 1.e-12, "transport")
        weights.append(w)
        stats.append(dict(common=len(matched), training_only=len(pt)-len(matched),
                          tv=float(abs(pt-pd).sum()/2.), ess=float(1./(w@w)),
                          maximum=float(w.max()*a.n), retained=float(pt[pd > 0.].sum())))
    return weights, stats


def weighted(law, y, w):
    prev = None
    for t in reversed(range(4)):
        g = law.tree.raw[t]
        b = law.beta[t]
        nums = utility(y[:, t], b[g])
        if prev is not None:
            nums += (3-t)*utility(prev, b[g])
        denom = np.bincount(g, w)*(4.-t)
        m = np.divide(np.bincount(g, w*nums), denom, out=np.zeros_like(denom), where=denom > 0.)
        prev = inverse(m, b)[g]
    return float(inverse(utility(prev, BASE)@w, BASE))


def counterfactual(book, act, weights):
    law = book.law
    ix = indices(act, law)
    cap = book.cap[ix, np.arange(len(ix))]
    y = book.rewards(cap[None])[0][0]
    return np.array([weighted(law, y, w) for w in [np.full(law.n, 1./law.n), *weights]])


def transfer(c, ids):
    return [[q[i] for i in group] for q, group in zip(c, ids[:3], strict=True)]


def measure(x, start, end):
    require(abs(float(x[0])-start) < 2.e-12, "original")
    v = np.r_[x, end]
    delta = np.diff(v)
    require(abs(float(delta.sum())-(end-start)) < 2.e-12, "decomposition")
    return dict(mixed=v.tolist(), differences=delta.tolist())


@torch.no_grad()
def run():
    start = time.monotonic()
    files = ["tree_safe_eval.py", "tree_safe.py", "tree_policy_eval.py", "tree_policy.py",
             "tree-safe-plans.json", "tree-policy-plans.json", "tree-policy-evaluation.json"]
    sig = {k:digest(k) for k in files}
    safe, fit, ev = [read(k) for k in files[-3:]]
    for z in (safe, fit, ev):
        check_sources(z)
    n, train, _ = initialize(False)
    m, dev, _ = initialize(True)
    a, b = Law(train.tree), Law(dev.tree)
    source, target = Book(n, train, a), Book(m, dev, b)
    it, jt = codes(train), codes(dev)
    require(it[:3] == fit["codes"] == safe["codes"] and jt[:3] == ev["codes"], "codes")
    ids, missed = lookup(it, jt)
    result = dict(sources=sig, n=b.n, missing=list(map(len, missed)), models=[])
    if any(missed):
        require(not any(missed[:3]), "unsupported policy")
    else:
        w, result["support"] = transports(a, b, ids)
    for i, choice in enumerate(safe["models"]):
        source.select(i)
        target.select(i)
        on = ev["reports"][i]["rows"]["on"]
        require(target.replay(124) == on, "same baseline")
        model = dict(cases=[])
        if not any(missed):
            ref = counterfactual(source, [[4]*k for k in a.tree.width[:3]], w)
            z = counterfactual(source, fit["plans"][i]["recursive"]["choices"], w)
            def advantage(data):
                r = data["reports"][i]["rows"]
                return r["recursive"]["metrics"][3]-r["on"]["metrics"][3]
            model["empirical"] = measure(z-ref, advantage(fit), advantage(ev))
        for p, mode in zip(choice["plans"], MODELS, strict=True):
            require((p["kind"], p["rho"]) == mode, "treatment")
            row = compare(target, transfer(p["choices"], ids), on)
            if not any(missed):
                row["transfer"] = measure(counterfactual(source, p["choices"], w)-ref,
                                          p["price"]["gain"], row["gain"])
            model["cases"].append(row)
        result["models"].append(model)
        print("transfer", i, round(time.monotonic()-start, 2), flush=True)
    require(len(DESIGN) == len(result["models"]) and all(digest(k) == v for k, v in sig.items()), "seal")
    result["seconds"] = time.monotonic()-start
    with Path("tree-safe-evaluation.json").open("x") as f:
        json.dump(result, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    run()
