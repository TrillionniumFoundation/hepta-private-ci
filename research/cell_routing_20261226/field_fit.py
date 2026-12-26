"""Two fixed-width learners plus direct table edits. Only public simulated train and dev here."""
from pathlib import Path
import json
import sys

import numpy as np

from argument_model import (EPOCHS,RIDGES,SEED,all_true,assess,eligible,
                            loss,minibatch,pick)
from argument_stage import load
from field_message import MODES,message,extend
from field_planes import Native,edit,ALPHA,outcomes
from lexical_fit import clock
from method_data import sha
from method_stage import sources
from prefix import require

FILES = ("FIELD_POOL_PLAN.md","field_fit.py","field_planes.cc","field_planes.py","field_message.py",
         "argument_stage.py","argument_model.py","argument_fit1.json","argument_fit2.json")
ARMS = ("ridge","bp",*MODES)


def regress(d):
    ix = eligible(d)
    width = d.x.shape[1]
    g,b = np.zeros((width,width)),np.zeros(width)
    for j in range(0,len(ix),2048):
        x,_,seg,y = minibatch(d,ix[j:j+2048])
        z = x[y][seg]-x
        g += z.T@z
        b += z.sum(axis=0)
    for r in RIDGES:
        yield r,[np.linalg.solve(g+r*np.eye(width),b)]


def train(d):
    ix = eligible(d)
    width = d.x.shape[1]
    rng = np.random.default_rng(SEED)
    p = [np.zeros(width),np.random.default_rng(SEED+1).normal(0,0.15,(width,16)),np.zeros(16)]
    state = [(np.zeros_like(a),np.zeros_like(a)) for a in p]
    t = 0
    for epoch in range(1,max(EPOCHS)+1):
        ids = rng.permutation(ix)
        eta = 0.005/(1+0.1*(epoch-1))
        for i in range(0,len(ids),512):
            t += 1
            _,grad = loss(*minibatch(d,ids[i:i+512]),p)
            for (m,v),a,g in zip(state,p,grad,strict=True):
                m *= 0.9
                v *= 0.999
                m += 0.1*g
                v += 0.001*g*g
                a -= eta*(m/(1-0.9**t))/(np.sqrt(v/(1-0.999**t))+1e-8)
        if epoch in EPOCHS:
            yield epoch,p


def quality(d,pred,ties):
    good = pred==d.target
    return dict(ties=ties,objects=int((all_true(good,d.field_end)&(d.extra==0)).sum()),correct=int(good.sum()))


def sparse(stats):
    den = stats.sum(axis=2).ravel()
    keep = np.flatnonzero(den>0)
    short = np.column_stack((keep,stats.reshape(-1,2)[keep])).astype("<u4")
    out = np.zeros_like(stats)
    out.reshape(-1,2)[short[:,0]] = short[:,1:]
    require(len(short)>0 and np.array_equal(out,stats),"sparse counts")
    return dict(nonempty=len(short),bytes=short.nbytes,body=sha(short),dense=stats.nbytes,stats=sha(stats),
                totals=stats.sum(axis=1)[0].tolist())


def shards(native,d,codes,full,alpha):
    parts = [native.count(codes,outcomes(d,(j,))) for j in range(4)]
    require(np.array_equal(sum(parts),full),"merge")
    dropped = []
    for j,t in enumerate(parts):
        replay = native.count(codes,outcomes(d,tuple(i for i in range(4) if i!=j)))
        cut = full-t
        require(np.array_equal(cut,replay) and np.array_equal(edit(cut,alpha),edit(replay,alpha)),"withdraw")
        dropped.append(dict(rebuilt=sha(replay),weights=sha(edit(cut,alpha))))
    return dict(parts=[sparse(z) for z in parts],withdrawn=dropped)


def best(records):
    return max(records,key=lambda q:(q["objects"],q["correct"]))


def single(native,train0,dev0,xt,xd,arm,bundle):
    mode = arm if arm in MODES else "both"
    t = clock()
    d,v = extend(train0,xt,mode),extend(dev0,xd,mode)
    s = clock()
    overhead = dict(copy=(s-t).tolist())
    if arm in MODES:
        kt = native.keys(d.x)
        count = native.count(kt,outcomes(d))
        a = clock()
        kd = native.keys(v.x)
        b = clock()
        overhead.update(train_projection_and_count=(a-s).tolist(),dev_projection=(b-a).tolist())
        it = ((alpha,[edit(count,alpha)]) for alpha in ALPHA)
        bundle[arm] = count
    else:
        it = train(d) if arm=="bp" else regress(d)
    history,times = [],[]
    t = clock()
    for key,p in it:
        u = clock()
        if arm in MODES:
            result = quality(v,*pick(native.score(kd,p[0]),v.bound))
        else:
            result = assess(v,p)
        r = dict(point=key,**result,weights=[sha(q) for q in p])
        history.append(r)
        if arm not in MODES and best(history) is r:
            for j,w in enumerate(p):
                bundle[f"{arm}{j}"] = w.copy()
        a = clock()
        times.append(dict(fit=(u-t).tolist(),dev=(a-u).tolist()))
        t = a
    info = dict(selected=best(history),history=history)
    overhead["sweep"] = times
    if arm in MODES:
        t = clock()
        info["counts"] = sparse(count)
        info["replay"] = shards(native,d,kt,count,info["selected"]["point"])
        overhead["audit"] = (clock()-t).tolist()
    return info,overhead


def main(folder,out,lib,reverse):
    native = Native(lib)
    d,v = load(folder,"train"),load(folder,"dev")
    t = clock()
    xt = message(d.x,d.bound)
    a = clock()
    xd = message(v.x,v.bound)
    ns = dict(train_message=(a-t).tolist(),dev_message=(clock()-a).tolist())
    doc = dict(code=sources(FILES),messages=[sha(xt),sha(xd)],models={},ns=ns)
    bundle = {}
    for k in reversed(ARMS) if reverse else ARMS:
        info,z = single(native,d,v,xt,xd,k,bundle)
        doc["models"][k] = info
        ns[k] = z
        s = info["selected"]
        print(k,s["point"],s["objects"],s["correct"],flush=True)
    np.savez_compressed(out.with_suffix(".npz"),**bundle)
    out.with_suffix(".json").write_text(json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n")


def open_fit(src):
    record = json.loads(src.with_suffix(".json").read_text())
    require(record["code"]==sources(FILES),"fit source")
    heads = {}
    with np.load(src.with_suffix(".npz"),allow_pickle=False) as archive:
        for arm in ARMS:
            row = record["models"][arm]
            r = row["selected"]
            require(best(row["history"])==r,"selection")
            if arm in MODES:
                s = archive[arm]
                require(sparse(s)==row["counts"],"table")
                p = [edit(s,r["point"])]
            else:
                p = [archive[arm+str(i)] for i in range(len(r["weights"]))]
            require([sha(v) for v in p]==r["weights"],"weights")
            heads[arm] = p
    return heads


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:4]),bool(int(sys.argv[4])))
