"""A projected quadratic residual, compiled to one fixed tensor per action."""
from pathlib import Path
from hashlib import sha1,sha256
from time import perf_counter_ns as clock
import base64
import json
import os
import sys
import zlib
import numpy as np
import menu_retract as r

m = r.m
check = m.check
CUTOFF = 1e-11


def extra(path,data):
    pin = json.loads((m.HOME/"external_panels.json").read_bytes())
    blobs = {}
    for name,h in pin["files"]:
        check(Path(name).name==name and name not in blobs)
        raw = (path/name).read_bytes()
        check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h)
        blobs[name] = raw
    check(len(blobs)==9)
    v,t = [json.loads(blobs["massive_"+k+".json"]) for k in ("v","t")]
    check(t["prior"]==sha256(blobs["massive_v.json"]).hexdigest())
    doc = data["massive_panel"]
    check(t["panel"]==v["panel"]==sha256(m.encode(doc)+b"\n").hexdigest())
    check(v["second"]["terms"]==[k.replace("_"," ") for k in doc["actions"]])
    known = {int(k) for fields in doc["ids"].values() for k,_ in fields}
    panels = {}
    for name,meta,which,count in [("v",v,"second",220),("t",t,"third",213)]:
        stem = "massive_"+name+"_features_"
        z = bytearray()
        for j,f in enumerate(sorted(k for k in blobs if k.startswith(stem))):
            check(f==stem+("%02d.json"%j))
            offset,digest,encoded = json.loads(blobs[f])
            block = base64.b64decode(encoded,validate=True)
            check(offset==len(z) and sha256(block).hexdigest()==digest)
            z.extend(block)
        spec = meta["streams"]["features"]
        check(len(z)==spec["stored_bytes"] and sha256(z).hexdigest()==spec["stored_sha256"])
        codec = zlib.decompressobj()
        raw = codec.decompress(z,1048576)
        check(codec.eof and not codec.unconsumed_tail and not codec.unused_data)
        check(sha256(raw).hexdigest()==spec["unpacked_sha256"])
        rows = meta[which]["selection"]
        check(len(rows)==count and meta[which]["count"]==10*count)
        ids = {int(k) for k,_ in rows}
        check(len(ids)==count and not ids&known)
        known.update(ids)
        a = np.frombuffer(raw,dtype="i1").reshape(-1,63).astype(float)
        check(list(a.shape)==spec["shape"] and np.max(abs(a))<=124)
        if name=="v":
            h = a[-60:]
            prior = np.vstack(((h/(4*np.linalg.norm(h,axis=1)[:,None])).T,np.zeros(60)))
            a = a[:-60]
        check(len(a)==count*10 and a.shape[1]==63)
        panels[name] = (np.column_stack((a/31,np.ones(len(a)))),
                        np.repeat([int(j) for _,j in rows],10),np.tile(np.arange(10),count))
    return prior,panels


def setup(base,supp,more):
    data = r.t.inputs(base,supp)
    feat,masks,_,y,lang = r.panel(data)
    x = feat["e"]
    pref,batches = extra(more,data)
    fit = np.flatnonzero(masks[:3,1].any(axis=0))
    check(len(fit)==114 and max(fit)<m.N)
    panels = {"first":(x[m.DEV:],y[m.DEV:],lang),**batches}
    return x[fit],y[fit],x[m.N:m.DEV],pref,panels


def unit(x):
    return x/np.linalg.norm(x,axis=1)[:,None]


def outer(u):
    return (u[:,:,None]*u[:,None,:]).reshape(len(u),-1)


def basis(a):
    values,vectors = np.linalg.eigh((a+a.T)/2)
    check(values[0]>-1e-8)
    keep = values>max(values[-1]*CUTOFF,1e-14)
    return values[keep],vectors[:,keep]


def protect(x,anchors):
    u,w = unit(x),unit(anchors)
    values,vectors = basis((w@w.T)**2)
    cross = (u@w.T)**2
    subtract = ((cross@vectors)/values)@vectors.T
    gram = (u@u.T)**2-subtract@cross.T
    return u,w,subtract,(gram+gram.T)/2,len(values)


def objective(f,target,z):
    err = f@z-target
    return (np.sum(err*err)+np.sum(z*z))/2,f.T@err+z


def fit(gram,target,method):
    if method=="solve":
        return np.linalg.solve(gram+np.eye(len(gram)),target)
    values,vectors = basis(gram)
    f = vectors*np.sqrt(values)
    z = np.zeros((len(values),target.shape[1]))
    if method=="bp":
        # One actual reverse derivative and direction-wise curvature.
        g = f.T@(f@z-target)+z
        z -= g/(1+values[:,None])
    elif method=="adam":
        mu,nu = np.zeros_like(z),np.zeros_like(z)
        for step in range(1,17):
            g = f.T@(f@z-target)+z
            mu = .9*mu+.1*g
            nu = .999*nu+.001*g*g
            z -= .02*(mu/(1-.9**step))/(np.sqrt(nu/(1-.999**step))+1e-8)
    else:
        raise ValueError("unknown method")
    return (vectors/np.sqrt(values))@z


def compile_tensor(prep,c):
    u,w,t,_,_ = prep
    return outer(np.vstack((u,w))).T@np.vstack((c,-t.T@c))


def infer(x,parent,tensor):
    out = []
    for start in range(0,len(x),256):
        a = x[start:start+256]
        out.append(a@parent+outer(unit(a))@tensor)
    return np.vstack(out)


def external_bp(x,y,p,q,linear):
    # Upstream fixed 16-step reference with the same semantic prior scale as its grid winner.
    z = x@(64*p)
    t = np.eye(60)[y]
    if linear:
        w = [np.zeros((64,60))]
    else:
        rng = np.random.default_rng(9300)
        w = [rng.normal(size=(64,32))/8,np.zeros((32,60)),np.zeros(60)]
    mu,nu = [[np.zeros_like(u) for u in w] for _ in range(2)]
    for i in range(1,17):
        if linear:
            scores = z+x@w[0]
        else:
            h = np.tanh(x@w[0])
            scores = z+h@w[1]+w[2]
        prob = np.exp(scores-scores.max(axis=1,keepdims=True))
        d = (prob/prob.sum(axis=1,keepdims=True)-t)/len(y)
        grad = [x.T@d] if linear else [x.T@((d@w[1].T)*(1-h*h)),h.T@d,d.sum(axis=0)]
        for j,g in enumerate(grad):
            mu[j] = .9*mu[j]+.1*g
            nu[j] = .999*nu[j]+.001*g*g
            w[j] -= .02*(mu[j]/(1-.9**i))/(np.sqrt(nu[j]/(1-.999**i))+1e-8)
    if linear:
        return q@(64*p)+q@w[0]
    return q@(64*p)+np.tanh(q@w[0])@w[1]+w[2]


METHODS = ("linear","unprotected","solve","bp","adam")


def run(kind,x,y,old,prior,q):
    start = clock()
    p = 2*prior
    target = np.eye(60)[y]-x@p
    if kind=="linear":
        setup_end = clock()
        model = p+np.linalg.solve(x.T@x+64*np.eye(x.shape[1]),x.T@target)
        solved = finish = clock()
        scores = q@model
    elif kind=="unprotected":
        u = unit(x)
        gram = (u@u.T)**2
        setup_end = clock()
        c = fit(gram,target,"solve")
        solved = clock()
        model = outer(u).T@c
        finish = clock()
        scores = infer(q,p,model)
    else:
        pre = protect(x,old)
        setup_end = clock()
        c = fit(pre[3],target,kind)
        solved = clock()
        model = compile_tensor(pre,c)
        finish = clock()
        scores = infer(q,p,model)
    choice = m.top(scores)
    done = clock()
    return model,scores,choice,[setup_end-start,solved-setup_end,finish-solved,finish-start,done-finish]


def collect(x,y,old,prior,q):
    rows = {}
    times = {k:[] for k in METHODS}
    for rep in range(-1,10):
        for k in METHODS if rep%2==0 else METHODS[::-1]:
            w,score,choice,ns = run(k,x,y,old,prior,q)
            if rep<0:
                rows[k] = (w,score,choice)
            else:
                check(np.array_equal(choice,rows[k][2]),"repeat disagreement")
                times[k].append(ns)
    return rows,times


def score(panels,acts):
    ans = {}
    first = 0
    for name,(x,y,lang) in panels.items():
        stop = first+len(y)
        new = lang>=4
        base = acts["parent"][first:stop]==y
        rows = {}
        for k,v in acts.items():
            ok = v[first:stop]==y
            counts = np.bincount(lang[ok],minlength=10).tolist()
            gain = np.bincount(lang[ok],minlength=10)-np.bincount(lang[base],minlength=10)
            pairs = [int((ok&~base&new).sum()),int((base&~ok&new).sum())]
            check(sum(gain[4:])==pairs[0]-pairs[1])
            rows[k] = dict(lang=counts,seen=sum(counts[:4]),fresh=sum(counts[4:]),
                           switches=pairs,stable=bool(min(gain[4:])>=0 and sum(gain[4:])>0))
        ans[name] = rows
        first = stop
    check(all(len(v)==first for v in acts.values()))
    check([ans["t"][k]["fresh"] for k in ("parent","linear","L16","B16")]==[585,593,609,596])
    return ans


def report(base,supp,more,seal):
    x,y,old,p,panels = setup(base,supp,more)
    q = np.vstack([u for u,_,_ in panels.values()])
    rows,times = collect(x,y,old,p,q)
    acts = {k:t[2] for k,t in rows.items()}
    acts["parent"] = m.top(q@(2*p))
    for k in ("L16","B16"):
        acts[k] = m.top(external_bp(x,y,p,q,k=="L16"))
    before = old@(2*p)
    saved = {}
    quality = {}
    for k,(w,_,_) in rows.items():
        after = old@w if k=="linear" else infer(old,2*p,w)
        quality[k] = {"max":float(abs(after-before).max()),"changed":int((m.top(after)!=m.top(before)).sum())}
        saved[k] = m.top(after).tolist()
    encoded = {"external":{k:v.tolist() for k,v in acts.items()},"old":saved}
    with seal.open("xb") as f:
        f.write(m.encode(encoded))
        f.flush()
        os.fsync(f.fileno())
    drift = float(np.max(abs(rows["solve"][1]-rows["bp"][1])))
    equal = bool(np.array_equal(acts["solve"],acts["bp"]))
    fit_stats = {k:np.median(t,axis=0).tolist() for k,t in times.items()}
    pre = protect(x,old)
    kept = all(quality[k]["changed"]==0 and quality[k]["max"]<1e-8 for k in ("solve","bp"))
    return dict(sha256=m.digest(encoded),times=times,median_ns=fit_stats,old=quality,
                scores=score(panels,acts),old_rank=int(np.linalg.matrix_rank(old)),
                quadratic_rank=pre[4],fit_rank=len(basis(pre[3])[0]),fresh_max_error=drift,
                exact_actions=equal,passed=bool(kept and drift<1e-8 and equal),
                anchor_count=len(old),training=len(x),test=len(q),production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
