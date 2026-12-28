"""Interleaved CPU costs of end-to-end fits on the original, unsigned training panel."""
import sys
sys.dont_write_bytecode = True
import probe as q
import compact
import jet
import factor
from time import perf_counter, thread_time
import json
import platform
import numpy as np

METHODS = ("hx", "tanh", "even_pool", "flat", "jet", "compact_square", "compact_hx", "kernel")
DIRECT = METHODS[3:]


def direct(kind, x, y):
    labels = np.eye(10)[y]
    if kind=="flat":
        w,b = jet.lda(x.reshape(len(x),-1), labels)
        return lambda t: t.reshape(len(t),-1)@w+b
    if kind=="kernel":
        v = x.reshape(len(y),-1)
        scale = (v*v).sum(1).mean()
        K = (v@v.T/scale)**2
        mu = labels.mean(0)
        coeff = np.linalg.solve(K+.05*np.eye(len(y)), labels-mu)
        return lambda t: (t.reshape(len(t),-1)@v.T/scale)**2@coeff+mu
    if kind=="jet":
        a,w = jet.bank(x,y)
        f = jet.features("jet",x@a,w,True)
        take,_ = jet.select(f,labels)
        weight,b = jet.lda(f[:,take].reshape(len(x),-1),labels)
        a,w = a[:,take],w[take]
        return lambda t: jet.features("jet",t@a,w,True).reshape(len(t),-1)@weight+b
    act = {"compact_hx":"hx","compact_square":"square"}[kind]
    a,u,_,_ = compact.basis(x,labels)
    f = compact.response(act,compact.project(x,a,u))
    take = compact.choose(f,labels)
    w,b = jet.lda(f[:,take],labels)
    a,u = a[:,take],u[:,take]
    return lambda t: compact.response(act,compact.project(t,a,u))@w+b


def timed(name,data,kind,seed, warmup=False):
    (x,y,_), (dev,_,_), (test,target,_) = data
    wall, cpu = perf_counter(), thread_time()
    if kind in DIRECT:
        model = direct(kind,x,y)
        model(dev)
        z = model(test)
        r = q.exp.metrics(z,target,None)
    else:
        r, _ = q.train(name,data,kind,seed,False,epochs=1 if warmup else 30)
    return dict(method=kind, wall=perf_counter()-wall, cpu=thread_time()-cpu,
                seed=seed, acc=r["acc"], correct=r["correct"])


def run(name):
    data = q.exp.load_data(name, q.HERE.parents[1]/"audio")
    before = json.loads((q.HERE/f"{name}_clean.json").read_text())
    compacted = json.loads((q.HERE/"compact.json").read_text())[name]
    jetrow = json.loads((q.HERE/"jet.json").read_text())["runs"][name+"_tail"]["models"]["jet"]
    for k in METHODS:
        timed(name,data,k,7,True)
    rows = []
    for seed in q.exp.SEEDS:
        for k in np.random.default_rng(seed+3106).permutation(METHODS).tolist():
            row = timed(name,data,k,seed)
            if k=="jet":
                ref = jetrow
            elif k=="kernel":
                ref = compacted["oracle"]
            elif k in ("compact_hx","compact_square"):
                ref = compacted["rows"][k.split("_")[1]+"_own"]
            elif k=="flat":
                ref = next((v for v in rows if v["method"]==k),row)
            else:
                ref = next(v for v in before if v["kind"]==k and v["seed"]==seed)
            assert row["correct"] == ref["correct"]
            rows.append(row)
            print(name,seed,k,round(row["cpu"],4),flush=True)
    result = {}
    for k in METHODS:
        runs = [r for r in rows if r["method"]==k]
        info = dict(acc=float(np.mean([v["acc"] for v in runs])))
        for field in ("wall","cpu"):
            vals = np.array([v[field] for v in runs])
            ref = np.array([v[field] for v in rows if v["method"]=="hx"])
            info[field] = dict(median=float(np.median(vals)), interval=[float(min(vals)),float(max(vals))],
                               median_ratio=float(np.median(ref/vals)))
        result[k]=info
    return dict(summary=result,runs=rows)


if __name__=="__main__":
    stats = dict(python=platform.python_version(),numpy=np.__version__)
    for name in ("audio","digits"):
        stats[name] = run(name)
    q.save(q.HERE/"runtime.json", stats)
