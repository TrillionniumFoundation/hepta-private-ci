"""Full-model comparison of fixed, dynamic, and fixed-neutral gradient directions."""
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import torch

from hard_paths import hard
from join_eval import ce
from risk_value import evaluate
from tower import (ROOT, TRAIN, TEST, Study, check, file_hash, chunks, fingerprint, identity,
                   seal, value, tree, output, peak, assets)

RADIUS = 1./64
ARMS = ("base", "F", "B", "R")
METRICS = ("soft_fixed", "soft_budget", "soft_direct", "hard_fixed", "hard_budget", "hard_direct")


def read(p):
    return json.loads(p.read_bytes())


def load_gradient(s, source, path):
    r = read(source)
    g = r["gradient"]
    check(g["original"] == s.stamp and g["manifest"] == file_hash(s.pin)
          and r["tensor_file"] == file_hash(path), "bound gradient")
    check(all(file_hash(ROOT/k) == v for k, v in r["sources"].items()), "bound sources")
    d = torch.load(path, weights_only=True, mmap=True, map_location="cpu")
    check(list(d) == list(s.all), "gradient order")
    for k, p in s.all.items():
        check(p.grad is None and d[k] is not None and p.shape == d[k].shape and p.dtype == d[k].dtype, "dense")
        p.grad = d[k]
    check(fingerprint(s.all, True) == g["derivative"], "derivative")
    for p in s.all.values():
        p.grad = None
    return g, d


def block(*args):
    return zip(*(chunks(t) for t in args), strict=True)


def projection(s, fixed, budget, u, v):
    groups = {}
    for family, entries in s.families().items():
        xy = math.fsum(float((x.double()*y.double()).sum()) for k in entries for x, y in block(u[k], v[k]))
        groups[family] = dict(xy=xy, xx=fixed["groups"][family]["norm"]**2,
                              yy=budget["groups"][family]["norm"]**2)
    def total(k):
        return math.fsum(t[k] for t in groups.values())
    xx, yy, xy = map(total, ("xx", "yy", "xy"))
    a = xy/xx
    for family, entries in s.families().items():
        g = groups[family]
        g["rr"] = math.fsum(float((y.double()-a*x.double()).square().sum()) for k in entries
                            for x, y in block(u[k], v[k]))
        g["xr"] = g["xy"]-a*g["xx"]
    rr = total("rr")
    check(abs(yy-a*a*xx-rr) < 1.e-12*yy and abs(total("xr")) < 1.e-12*math.sqrt(xx*yy), "orthogonal")
    return dict(groups=groups, coefficient=a, cosine=xy/math.sqrt(xx*yy), fraction=math.sqrt(rr/yy),
                norms=dict(F=math.sqrt(xx), B=math.sqrt(yy), R=math.sqrt(rr)))


@torch.no_grad()
def install(s, before, u, v, geom, arm):
    a = geom["coefficient"]
    count, clamps, dd, dx, dy = {}, 0, [], [], []
    for k, p in s.all.items():
        p.copy_(before[k])
        if arm == "base":
            continue
        scale = -RADIUS/geom["norms"][arm]
        if arm == "R":
            for t, x, y in block(p, u[k], v[k]):
                t.add_((y.double()-a*x.double()).to(t.dtype), alpha=scale)
        else:
            p.add_((u if arm == "F" else v)[k], alpha=scale)
        family = s.part(k,p)
        if family == "hepta":
            key = k.removeprefix("hepta.")
            cap = 1. if key.startswith("phase.U_") or key == "projection.weight" else 4.
            clamps += int(torch.count_nonzero(abs(p) > cap))
            p.clamp_(-cap, cap)
        for t, b, x, y in block(p, before[k], u[k], v[k]):
            d = t.double()-b.double()
            count[family] = count.get(family, 0)+int(torch.count_nonzero(d))
            dd.append(float(d.square().sum()))
            dx.append(float((d*x.double()).sum()))
            dy.append(float((d*y.double()).sum()))
    stamp = fingerprint(s.all)
    check((arm == "base") == (stamp == s.stamp), "actual movement")
    return dict(weights=stamp, changed=count, clamps=clamps, movement=math.sqrt(math.fsum(dd)),
                hepta=identity(s.head), suffix=seal(s.live), predicted=dict(fixed=-math.fsum(dx),
                budget=-math.fsum(dy)))


def pair(x, y):
    d = np.array(x)-np.array(y)
    deletion = [ce(np.delete(x,i))-ce(np.delete(y,i)) for i in range(len(d))]
    return dict(change=ce(x)-ce(y), mean=float(d.mean()), wins=int((d>1.e-12).sum()),
                losses=int((d< -1.e-12).sum()), omission=[min(deletion), max(deletion)],
                worst=float(d.min()), best=float(d.max()))


def summarize(rows):
    ans = {k: dict(ce=ce([r[k] for r in rows]), mean=float(np.mean([r[k] for r in rows]))) for k in METRICS}
    for k in ("fee","stop","quality","gross","worst_text"):
        ans[k] = np.mean([r[k] for r in rows],axis=0).tolist()
    ans["repricing"] = {k:pair([r[k+"_budget"] for r in rows], [r[k+"_fixed"] for r in rows])
                        for k in ("soft","hard")}
    return ans


def score(s, x, i):
    y = s.ctx.targets(i)
    _, logits, r, _ = tree(s.head, x, y)
    row = dict(soft_direct=float(r[0]))
    law = torch.stack(logits).softmax(1).numpy()
    for kind in ("fixed", "budget"):
        a = float(value(logits, r, kind))
        check(abs(a-evaluate(law, r.numpy(), kind)[0]) < 1.e-11, "soft CE")
        row["soft_"+kind] = a
    h, _, _ = hard(s.head, x, y)
    return dict(**row, **h)


def compare(rows):
    pairs = {}
    for j, a in enumerate(rows):
        for b in list(rows)[:j]:
            pairs[a+"-"+b] = {k:pair([r[k] for r in rows[a]], [r[k] for r in rows[b]]) for k in METRICS}
    return pairs


@torch.no_grad()
def run(store, source, model, dst, phase):
    begin = time.monotonic()
    check(phase in ("training","evaluation"), "phase")
    train = phase == "training"
    ids = TRAIN if train else TEST
    out = store/f"tower-budget-{phase}.json"
    cache = store/f"budget-{phase}-cache.pt"
    check(not out.exists() and not cache.exists(), "fresh paths")
    names = ["TOWER_RISK.md","tower_budget.py","tower.py","tower_step.py","tower_directions.py",
             "tower-budget-gradient.json","tower-aggregate.json","tower-evaluation.json","tower-search.json",
             "hard_paths.py","risk_value.py","join_hard.py","join_eval.py"]
    if not train:
        names.append("tower-budget-training.json")
        training = read(store/names[-1])
        check(training["phase"] == "training" and training["restored"] and
              all(file_hash(ROOT/k)==v for k,v in training["sources"].items()), "frozen")
    s = Study(store, source, model, dst)
    fixed, u = load_gradient(s, store/"tower-aggregate.json", store/"tower-gradient.pt")
    budget, v = load_gradient(s, store/"tower-budget-gradient.json", store/"tower-budget.pt")
    geom = projection(s, fixed, budget, u, v)
    print("geometry",geom["cosine"],geom["fraction"],peak(),flush=True)
    before = {k:p.detach().clone() for k,p in s.all.items()}
    arms = ARMS if geom["fraction"] > 1.e-10 else ARMS[:-1]
    plans = {}
    for arm in arms:
        plans[arm] = install(s,before,u,v,geom,arm)
    check(install(s,before,u,v,geom,"base")==plans["base"],"reset")
    old = read(store/"tower-search.json")["arms"]["full"]["best"]
    f = plans["F"]
    check(old["radius"]==RADIUS and all(old[k]==f[k] for k in
          ("weights","suffix","hepta","changed","clamps","movement")), "F reproduction")
    if not train:
        check(geom == training["geometry"] and plans == training["steps"], "frozen directions")
    reference = read(store/"tower-evaluation.json")["train" if train else "evaluation"]["scores"]
    rows, scores, stored, clock = {}, {}, {}, {}
    for arm in arms:
        check(install(s,before,u,v,geom,arm)==plans[arm],"action")
        start = time.monotonic()
        rows[arm] = []
        features = []
        views = {k:p.detach().clone() for k,p in s.hepta.items()}
        for i in ids:
            x = s.ctx.features(s.live,i) if arm=="base" else s.feature(i)
            features.append(x.detach().clone())
            rows[arm].append(score(s,x,i))
            print(phase,arm,len(features),round(time.monotonic()-begin,1),peak(),flush=True)
        stacked = torch.stack(features)
        stored[arm] = dict(x=stacked,hepta=views,weights=plans[arm]["weights"],
                           features=fingerprint({"x":stacked}))
        scores[arm] = z = summarize(rows[arm])
        if arm in ("base","F"):
            ref = reference["base" if arm=="base" else "full"]
            for k in ("soft","hard"):
                for suffix, prev in (("_fixed",""),("_direct","_direct")):
                    check(abs(z[k+suffix]["ce"]-ref[k+prev]["ce"]) < 1.e-12,"original score")
        if train and arm=="base":
            check(abs(z["soft_budget"]["ce"]-budget["base_ce"])<1.e-12, "budget derivative point")
        clock[arm] = time.monotonic()-start
        check(fingerprint(s.all) == plans[arm]["weights"], "immutable")
    check(install(s,before,u,v,geom,"base")==plans["base"], "restored")
    s.ctx.check()
    check(assets(model)==s.revision, "assets")
    with cache.open("xb") as f:
        torch.save(dict(phase=phase,views=stored),f)
    output(out,dict(phase=phase,n=len(ids),geometry=geom,steps=plans,scores=scores,
                    pairs=compare(rows),features={k:r["features"] for k,r in stored.items()},
                    cache=file_hash(cache),restored=True,peak_kib=peak(),clock=clock,
                    radius=RADIUS,seconds=time.monotonic()-begin,sources={k:file_hash(ROOT/k) for k in names}))


if __name__=="__main__":
    run(*(Path(p) for p in sys.argv[1:5]),sys.argv[5])
