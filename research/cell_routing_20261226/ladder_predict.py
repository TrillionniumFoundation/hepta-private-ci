"""Predict all support budgets. Never read reserve or official label arrays."""
from pathlib import Path
from time import perf_counter_ns as now
import sys
import numpy as np

from circuit_bid import decision, propose, schedules
from circuit_recount import BIDS
from feedback_experts import MODE, fit, gradient
from massive_data import checked
from massive_panel import body, digest, require
from reserve_check import FROZEN
from reserve_trial import SOURCE
from wide_source import pin

LEVELS = (12, 24, 48, 90)
PANEL = ("dev", "reserve", "official")
HEADS = ("adaptive", "bp", "ridge", "majority")
SUPPORT = "35a55e026e9fa449bf8f7279996609d43e1ea2f68483cd9f11ebad6fb484a9f1"
LARGER = "9549f0fb896c27e525e020ac0f770d58fc65c7956ec5e04e175ed6548902618b"


def read(folder, settings, bids, larger, ext):
    meta = checked(folder / "source.json", SOURCE)
    extra = checked(ext / "support_ladder.json", SUPPORT)
    with np.load(folder / "arrays.npz", allow_pickle=False) as arr:
        q = {k:arr[k] for k in ("x","p","y","group","menu")}
        panels = [arr["v"], arr["z"]]
    for k,x in zip(("x","p","v","z"),(q["x"],q["p"],*panels),strict=True):
        require(pin(x) == meta["features"][k]["vectors"], k)
    for k in ("y","group","menu"):
        require(digest(q[k].tolist()) == meta["labels"][k], k)
    with np.load(larger, allow_pickle=False) as arr:
        x = arr["z"]
        require(pin(x) == checked(ext / "extend_source.json", LARGER)["vectors"], "official")
        panels.append(x)
    extra_x = np.load(ext / "extended.npy", allow_pickle=False)
    require(extra_x.shape == (11700,384) and pin(extra_x) == extra["vectors"], "extended")
    extra_y = np.tile(np.arange(150),78)
    require(digest(extra_y.tolist()) == extra["labels"], "append order")
    menus = checked(settings / "reserve_frozen.json", FROZEN)["menus"]
    bid = checked(bids / "circuit_bid.json", BIDS)
    groups = []
    for name, z in zip(PANEL, panels, strict=True):
        proposals = propose(q, menus, z)
        possible, price = schedules(proposals)[MODE]
        limits = bid["config"]["cuts"][MODE]
        old = np.column_stack([decision(possible[:,j],price[:,j],v)
                               for j,v in enumerate(limits)])
        expect = (bid["config"]["validation"][MODE]["decisions"] if name=="dev" else
                  bid["summary"][MODE]["decisions"] if name=="reserve" else
                  "ecc3023f31618900a9f445c9de424a5473cbbb6c56b87163bae8193c5f92afe2")
        require(digest(old.tolist()) == expect and possible.sum(1).max()<=1, "service mask")
        groups.append([(np.flatnonzero(col), old[col,j]) for j,col in enumerate(possible.T)])
    return q, extra_x, extra_y, panels, groups


def ridge(u,y,p):
    eye = np.eye(len(p))[y]
    a = np.eye(u.shape[1]) + u.T @ u
    b = u.T @ eye
    return np.linalg.solve(a,b)


def check(u, y, w, start):
    # Normalize the full level first. Recompute both sides by additive row blocks.
    target = np.eye(w.shape[1])[y]
    a, b = np.eye(u.shape[1]), np.zeros_like(w)
    for block in (slice(start),slice(start,None)):
        a += u[block].T @ u[block]
        b += u[block].T @ target[block]
    delta = np.max(np.abs(a@w - b))
    require(delta < 1e-9, "normal equations")
    return int(np.ceil(delta*10**15))


def train(kind, x, y, p):
    org = x.mean(axis=0)
    def unit(a):
        r = a-org
        return r/np.linalg.norm(r,axis=1,keepdims=True)
    u, labels = unit(x), unit(p)
    if kind == 0:
        model = fit(u,y,labels)
    elif kind == 1:
        model = gradient(u,y,labels,[0,16,16])
    else:
        model = ridge(u,y,labels)
    return model, org


def features(z,org):
    x = z-org
    return x / np.linalg.norm(x,axis=1,keepdims=True)


def predict(level, q, xtra, ytra, panels, groups):
    k = (level-12)*150
    x = np.concatenate([q["x"],xtra[:k]])
    y = np.concatenate([q["y"],ytra[:k]])
    require(np.array_equal(np.bincount(y), np.full(150,level)),"exposure")
    stamp = now()
    wg, org = train(2,x,y,q["p"])
    time_global = now()-stamp
    residuals = [check(features(x,org), y, wg, 1800)]
    z = np.vstack(panels)
    offsets = np.cumsum([0]+[len(t) for t in panels])
    all_scores = features(z,org) @ wg
    require(np.isfinite(all_scores).all(), "nonfinite scores")
    output = {p:[] for p in PANEL}
    elapsed = np.zeros((5,3),np.int64)
    for j,m in enumerate(q["menu"]):
        inv = np.full(150,-1)
        inv[m] = np.arange(len(m))
        use = inv[y]>=0
        xx, yy, pp = x[use], inv[y[use]], q["p"][m]
        fitted = {}
        for repeat in range(-1,5):
            for step in range(3):
                kind = (step+repeat+j) % 3
                tick = now()
                model, shift = train(kind,xx,yy,pp)
                ns = now()-tick
                if repeat >= 0:
                    elapsed[repeat,kind] += ns
                fitted[kind] = model
        local = features(xx, shift)
        residuals.append(check(local, yy, fitted[2], 180))
        for t, name in enumerate(PANEL):
            ids, old = groups[t][j]
            v = features(panels[t][ids],shift)
            a,b,c = fitted[0].act(v),fitted[1].act(v),(v @ fitted[2]).argmax(1)
            majority = np.where(b==c,b,a)
            answers = np.column_stack([a,b,c,majority])
            global_scores = all_scores[offsets[t]+ids]
            winner = global_scores.argmax(axis=1)
            margin = global_scores.max(1)-np.partition(global_scores,-2,axis=1)[:,-2]
            allowed = np.flatnonzero((winner == m[majority]) & ~old)
            take = allowed[np.lexsort((ids[allowed], -margin[allowed]))][:3]
            require(len(np.unique(ids)) == len(ids) and np.all((0<=answers)&(answers<15)),
                    "action inventory")
            output[name].append(dict(ids=ids.tolist(), old=old.tolist(), answers=answers.tolist(),
                                     take=take.tolist(), eligible=int(len(allowed))))
    timing = dict(domain_ns=elapsed.tolist(), global_ns=time_global, residual_femto=residuals)
    return output,timing


def run(out, *args):
    data = read(*args)
    out.mkdir()
    masks, costs = {}, {}
    for level in LEVELS:
        output, timing = predict(level, *data)
        key = str(level)
        masks[key], costs[key] = digest(output), timing
        print(key,masks[key],max(timing["residual_femto"]),flush=True)
        (out / (key+".json")).write_bytes(body(output)+b"\n")
    (out / "ladder_actions.json").write_bytes(body(dict(levels=LEVELS,heads=HEADS,panels=PANEL,
        source=SUPPORT, masks=masks, main=[90,3,1]))+b"\n")
    (out / "ladder_work.json").write_bytes(body(costs)+b"\n")


if __name__ == "__main__":
    run(*map(Path,sys.argv[1:]))
