"""Same rows, task labels and starting logits. No score split is loaded here."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from compact import D, Q, RIDGE, development, identity, logits, moments, q24, rls_block, score, solve, system
from prefix import DOMAINS, HERE, require

STEPS = (0,1,2,4,8,16,32,64,128)
ORDER = ("direct","online","head_adam","full_bp")


def loss_grad(x, y, params):
    w, u, v = params
    h = np.maximum(x @ u, 0)
    err = x @ w + h @ v - y
    loss = 0.5*((err*err).sum()+RIDGE*sum((a*a).sum() for a in params))
    return loss, [x.T @ err + RIDGE*w, x.T @ ((err @ v.T)*(h > 0)) + RIDGE*u,
                  h.T @ err + RIDGE*v]


def adam_steps(params, gradient):
    state = [(np.zeros_like(p),np.zeros_like(p)) for p in params]
    yield 0, params
    for t in range(1,max(STEPS)+1):
        grads = gradient(params)
        for (m,v),p,g in zip(state,params,grads,strict=True):
            m *= 0.9
            m += 0.1*g
            v *= 0.999
            v += 0.001*g*g
            p -= 0.01*(m/(1-0.9**t))/(np.sqrt(v/(1-0.999**t))+1e-8)
        if t in STEPS:
            yield t, params


def candidate(method, data, old, w0):
    if method == "full_bp":
        rng = np.random.default_rng(528)
        params = [w0.copy(),rng.normal(0,0.1,(D,64)),np.zeros((64,data.actions))]
        x, y = data.x.astype(float), np.eye(data.actions)[data.y]
        yield from adam_steps(params, lambda p: loss_grad(x,y,p)[1])
        return
    extra = data.subset(data.teacher == 2)
    if method == "online":
        inv = np.linalg.inv(system(old)[0])
        w = w0.copy()
        blocks = 0
        for sl in extra.blocks():
            inv,w = rls_block(inv,w,extra.x[sl],extra.y[sl])
            blocks += 1
        yield blocks,[w]
        return
    merged = old + moments(extra.x,extra.y,data.actions)
    if method == "direct":
        yield 1,[solve(merged)]
    elif method == "head_adam":
        a,b = system(merged)
        yield from adam_steps([w0.copy()], lambda p:[a @ p[0] - b])
    else:
        raise ValueError("unregistered arm")


def infer(x, params):
    if len(params) == 1:
        return logits(x,params[0]).argmax(axis=1)
    w,u,v = [q24(p)/Q for p in params]
    a = x @ w + np.maximum(x @ u,0) @ v
    return q24(a).argmax(axis=1)


def run_arm(method, data, dev, old, w0):
    start = clock()
    records, snapshots = {},{}
    elapsed = 0
    for step,params in candidate(method,data,old,w0):
        elapsed += clock()-start
        snapshots[step] = [p.copy() for p in params]
        metrics = score(dev,infer(dev.x,params))
        records[step] = {"train_ns":elapsed,"dev":metrics}
        start = clock()
    best = max(records,key=lambda t: records[t]["dev"]["old"]+records[t]["dev"]["new"])
    return best, records, snapshots, elapsed


def train(root, folder, output):
    Path(folder).mkdir(exist_ok=False)
    names = ("optimizers.py","compact.py","prefix.py","sources.json","ROUND3_PLAN.md")
    report = {"code": {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}}
    for domain in DOMAINS:
        selected, data, dev = development(root,domain)
        before = data.subset(data.teacher < 2)
        old = moments(before.x,before.y,before.actions)
        initial = solve(old)
        pooled = moments(data.x,data.y,data.actions)
        record = {"manifest":identity(domain,selected),"columns":selected,
                  "prior_rows":len(before.y),"total_rows":len(data.y),"methods":{}}
        stored = {"prior": initial}
        for method in ORDER:
            best,r,snapshots,_ = run_arm(method,data,dev,old,initial)
            if method in ("direct","online"):
                w = snapshots[best][0]
                error = float(np.max(np.abs(w-solve(pooled))))
                require(error < 1e-8, "pooled mismatch")
                record[method+"_max_weight_error"] = error
                record[method+"_ticks_different"] = int(np.count_nonzero(q24(w)!=q24(solve(pooled))))
            if 0 in snapshots:
                require(np.array_equal(infer(dev.x,snapshots[0]), infer(dev.x,[initial])), "start")
            for step,params in snapshots.items():
                for j,p in enumerate(params):
                    stored[f"{method}_{step}_{j}"] = p
            record["methods"][method] = {"selected":best,
                "dev":{k:v["dev"] for k,v in r.items()}}
        ref = record["methods"]["direct"]["dev"][1]
        for method in ORDER:
            row = record["methods"][method]
            row["first_joint"] = next((k for k,v in row["dev"].items()
                      if v["old"]>=ref["old"] and v["new"]>=ref["new"]),None)
        record["digest"] = {k:sha256(v.tobytes()).hexdigest() for k,v in stored.items()}
        report[domain] = record
        np.savez(Path(folder)/(domain+".npz"),**stored)
        print(domain,record["total_rows"],record["online_max_weight_error"],
              [(k,v["selected"],v["first_joint"]) for k,v in record["methods"].items()])
    with open(output,"x") as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__ == "__main__":
    train(*sys.argv[1:])
