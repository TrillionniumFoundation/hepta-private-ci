"""Retest all tree policies on complements of the original within-person draws."""
import json
import os
import time
from pathlib import Path
from hashlib import sha256

from pooled import grammar, DIGEST
from pooled_data import quantize, load
from tree_risk import np, torch, require, Panel, CUTOFF, DESIGN
from tree_policy import (initialize, Law, Book, read, digest, check_sources, indices, GRID,
                         utility, BASE)
from tree_policy_eval import lookup
from tree_safe import MODELS
from tree_safe_eval import codes, transfer, weighted


def sample(root):
    rng = np.random.default_rng(90271)
    seen, rest = [], []
    for key, size in (("train", 384), ("dev", 768)):
        data = load(root, key)
        groups = data["ids"]
        order = np.concatenate([rng.choice(np.flatnonzero(groups == k), size=size, replace=False)
                                for k in np.unique(groups)])
        rng.shuffle(order)
        omitted = np.setdiff1d(np.arange(len(groups)), order)
        require(len(order)+len(omitted) == len(groups) and not len(np.intersect1d(omitted, order)),
                "disjoint complement")
        raw = quantize(data, np.arange(len(groups)))
        seen.append(raw[order])
        rest.append((raw[omitted], groups[omitted]))
    require(sha256(np.vstack(seen).T.copy().tobytes()).hexdigest() == DIGEST, "prior draw")
    require([len(a[0]) for a in rest] == [11732, 796], "coverage")
    return seen, rest


def reconstruct(train, group):
    # Independent reconstruction of the public features needed by Panel.
    z = np.ascontiguousarray(np.vstack((train, group)))
    ids = z[:, 0].astype(int)+256*z[:, 1].astype(int)
    light = (z[:, 2:12:2].astype(int)+256*z[:, 3:12:2].astype(int))/65535.
    energy = z[:, 12:17]/255.
    motion = np.expm1((z[:, 17:22]/255.)*np.log(1001.))/1000.
    values = np.stack((light, energy, motion), -1)
    mask, truth = grammar()
    m, b = mask[ids], truth[ids]
    command = np.broadcast_to(np.eye(4)[ids//4000, None, :], m.shape)
    date = np.broadcast_to(np.eye(4), m.shape)
    x = np.concatenate((command, m, date), -1)
    base = (b[:, None, :4]*m).sum(-1)/m.sum(-1)
    for l, r in ((4, 8), (8, 33), (33, 43)):
        base *= b[:, None, l:r].mean(-1)
    return [torch.tensor(t, dtype=torch.float32) for t in
            (x, m, b, values[:, 0], values[:, 4], base, values[:, :4])]


def cells(mapping, cases):
    def constant(i):
        return [[int(a)]*len(code) for a, code in zip(GRID[i], mapping[:3], strict=True)]
    result = {"on": constant(124), "off": constant(0)}
    for k in ("recursive", "constant"):
        result[k] = cases[k]["choices"]
        for j in ("fixed", "calendar"):
            result[k+"_"+j] = constant(cases[k][j])
    return result


def deliver(book, plan):
    q = indices(plan, book.law)
    i = book.i
    cap = book.cap[q, np.arange(len(q))]
    ref = book.on[i]
    require((cap >= 0).all() and (cap.sum(2) == ref.sum(2)).all() and
            (cap.sum(1) == ref.sum(1)).all(), "margins")
    y, errors, charge, _ = book.rewards(cap[None])
    return y[0], errors[0], charge, np.any(cap != ref, axis=(1, 2))[book.law.leaf]


def audit(net, train, dev, raw, nominal, previous, safe, maps):
    x = reconstruct(*raw)
    error = 0.
    books = []
    for i, (panel, sl) in enumerate([(train, slice(None, CUTOFF)), (dev, slice(CUTOFF, None))]):
        clone = Panel(x, sl, "cpu")
        for field in ("features", "command", "labels", "y", "base", "start", "scale"):
            require(torch.equal(getattr(clone, field), getattr(panel, field)), field)
        require(codes(clone) == codes(panel) and all(np.array_equal(a, b) for a, b in
            zip(clone.tree.raw, panel.tree.raw, strict=True)), "records")
        links, missed = lookup(codes(train), codes(clone))
        require(not any(missed), "reference")
        law = Law(clone.tree)
        z = Book(net, clone, law)
        books.append(z)
        w = np.full(law.n, 1./law.n)
        for j, plan in enumerate(maps):
            z.select(j)
            for name, p in plan.items():
                value = weighted(law, deliver(z, transfer(p, links))[0], w)
                if name.startswith("stress"):
                    idx = int(name[6:])
                    old = safe[i]["models"][j]
                    target = old["cases"][idx] if i else old["plans"][idx]["price"]
                else:
                    target = (previous if i else nominal)["reports"][j]["rows"][name]
                error = max(error, abs(value-target["metrics"][3]))
        print("reference", law.n, error, flush=True)
    require(error < 2.e-12, "old CE")
    return error, books[0]


def compare(net, source, base, data, groups, maps):
    d = Panel(reconstruct(base, data), slice(CUTOFF, None), "cpu")
    law = Law(d.tree)
    z = Book(net, d, law)
    links, missing = lookup(codes(source.p), codes(d))
    people, g, n = np.unique(groups, return_inverse=True, return_counts=True)
    w = 1./(len(n)*n[g])
    require(abs(w.sum()-1.) < 1.e-13 and np.min(n) > 0, "people")
    result = dict(people=len(n), n=int(n.sum()), minimum=int(n.min()), maximum=int(n.max()),
                  missing=list(map(len, missing)), nodes=law.tree.width, models=[])
    if any(missing):
        return result
    weights = np.zeros(len(source.law.size[3]))
    weights[links[3]] = np.bincount(law.leaf, weights=w)
    v = (weights/source.law.size[3])[source.law.leaf]
    require(abs(v.sum()-1.) < 1.e-12, "transport")
    result.update(tv=float(abs(weights-source.law.size[3]/source.law.n).sum()*.5),
                  ess=float(1./(v@v)))
    require(torch.equal(net.scale, d.scale), "training units")
    individual = [(g == i).astype(float)/a for i, a in enumerate(n)]
    differences = {key: np.zeros(len(people)) for key in maps[0]}
    for i, plan in enumerate(maps):
        source.select(i)
        z.select(i)
        # Check all reachable observations, not just the chosen terminal portfolios.
        leaf_map = np.array(links[3])
        require((source.cap[:, leaf_map] == z.cap).all(), "book values")
        require(torch.equal(source.z[i, leaf_map], z.z[i]) and
                torch.equal(source.phys[i, leaf_map], z.phys[i]), "network values")
        case = {}
        for key, c in plan.items():
            y, e, fee, altered = deliver(z, transfer(c, links))
            x = deliver(source, c)[0]
            ce = weighted(law, y, w)
            held = weighted(source.law, x, v)
            values = np.array([weighted(law, y, a) for a in individual])
            avg = float(w@y.mean(1))
            cost = float(w@fee.mean(1))
            heads = w@e.mean(1)
            if key == "on":
                old, ref, old_heads, old_ce, old_fee = ce, held, heads, values, cost
            require(cost == old_fee, "fees")
            differences[key] += (values-old_ce)/len(maps)
            case[key] = dict(ce=ce, mean=avg, cost=cost, heads=heads.tolist(), changed=float(w@altered),
                             gain=ce-old, history=held-ref, target=(ce-old)-(held-ref),
                             utility=float(utility(ce, BASE)-utility(old, BASE)))
        result["models"].append(case)
        print("new", law.n, i, flush=True)
    result["person"] = {k: dict(average=float(x.mean()), worst=float(x.min()), best=float(x.max()),
                               wins=int((x > 1.e-12).sum()), losses=int((x < -1.e-12).sum()))
                        for k, x in differences.items()}
    return result


@torch.no_grad()
def run():
    start = time.monotonic()
    root = Path(os.environ["GRID_ROOT"])
    files = ["tree-policy-plans.json", "tree-policy-evaluation.json", "tree-safe-plans.json",
             "tree-safe-evaluation.json", "pooled_data.py", "tree_reserve.py", "TREE_RESERVE.md",
             "tree_safe_eval.py", "tree_policy.py", "tree_risk.py", "pooled.py"]
    sig = {k:digest(k) for k in files}
    nominal, previous, *safe = [read(k) for k in files[:4]]
    for k in (nominal, previous, *safe):
        check_sources(k)
    net, train, _ = initialize(False)
    dev = initialize(True)[1]
    seen, rest = sample(root)
    maps = []
    for i in range(len(DESIGN)):
        policies = cells(nominal["codes"], nominal["plans"][i])
        for j, p in enumerate(safe[0]["models"][i]["plans"]):
            policies[f"stress{j}"] = p["choices"]
        require(len(policies) == 17, "policies")
        maps.append(policies)
    error, source = audit(net, train, dev, seen, nominal, previous, safe, maps)
    groups = [compare(net, source, seen[0], *subset, maps) for subset in rest]
    require(all(digest(k) == v for k, v in sig.items()), "seal")
    output = dict(sources=sig, seconds=time.monotonic()-start, error=error,
                  modes=MODELS, repeats=groups)
    with Path("tree-reserve.json").open("x") as f:
        json.dump(output, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    run()
