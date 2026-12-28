"""Conditional portfolio of simultaneous within-modality residuals."""
import os
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import argparse
from itertools import product
from math import exp, fsum, log
from pathlib import Path
import io
import json
import sys
import time
import zipfile

import numpy as np
from scipy.optimize import minimize,linprog

from prepare import BANK, BANK_JSON, bound, write, dump
from residual import text_options,CODEC
from saved import check,decode,quality
from analyze import summary,paired

MASKS = sorted(product((0,1), repeat=3),key=lambda v:(sum(v),v))
FULL = (1,1,1)
ZERO = np.zeros(3)
PURE = np.eye(3)
RANGE = np.array([255,65535,255],float)


def fee(mask, prepaid):
    return (44+(1 if prepaid or not any(mask) else np.dot(mask,[8,8,16])))/256


def ce(g,p,risk):
    if risk==0:
        return float(p@g),p
    loc = float(np.min(g))
    w = p*np.exp(-risk*(g-loc))
    z = w.sum()
    return loc-log(z)/risk,w/z


def qualities(q0,g,h,w):
    q = q0.copy()
    q[:,1:] += g*w-h*w*w
    grad = np.zeros((len(q),4,3))
    grad[:,1:,:] = (g-2*h*w)[:,None,:]*np.eye(3)[None,:,:]
    return q,grad


def supporting_gap(q,dq,w,vertices,tilt):
    # Optimize only the relative tightness of the bound. Any row-simplex multipliers work.
    n = len(tilt)
    d = np.asarray(vertices)-w
    shift = np.einsum("ij,kj->ki",dq.sum(axis=1)/8,d)
    envelope = q[None,:,:]-q.min(axis=1)[None,:,None]+np.einsum("imj,kj->kim",dq,d)
    const = shift@tilt
    slope = (.5*envelope*tilt[None,:,None]).reshape(len(d),-1)
    eq = np.zeros((n,4*n+1))
    for i in range(n):
        eq[i,4*i:4*i+4] = 1
    res = linprog(np.r_[np.zeros(4*n),1],A_ub=np.c_[slope,-np.ones(len(d))],b_ub=-const,
                  A_eq=eq,b_eq=np.ones(n),bounds=[(0,None)]*(4*n)+[(None,None)],
                  method="highs",options={"dual_feasibility_tolerance":1e-10,
                                          "primal_feasibility_tolerance":1e-10})
    check(res.success,"support LP")
    prob = np.maximum(0.,res.x[:-1].reshape(n,4))
    prob /= prob.sum(axis=1,keepdims=True)
    # Evaluate the actual feasible majorant on every vertex. Do not use solver status as a bound.
    gap = (slope@prob.ravel()+const).max()
    check(np.isfinite(gap) and gap>=-1e-12,"negative gap")
    return max(0.,float(gap))


def optimize(q0,g,h,p,mask,risk=1):
    active = np.flatnonzero(mask)
    n = len(p)
    check(np.all(h>=0) and min(p)>=0 and abs(p.sum()-1)<1e-12, "quadratic")
    if len(active)==0:
        return ce(q0.sum(1)/8+q0.min(1)/2,p,risk)[0],ZERO.copy(),0.
    def objective(u):
        q,dq = qualities(q0,g,h,u[:3])
        value,tilt = ce(q.sum(1)/8+u[3:]/2,p,risk)
        return -value,-np.r_[tilt@dq.sum(axis=1)/8,tilt/2]
    def constraints(u):
        q,_ = qualities(q0,g,h,u[:3])
        return np.r_[1-u[:3].sum(),(q-u[3:,None]).ravel()]
    def derivative(u):
        _,dq = qualities(q0,g,h,u[:3])
        jac = np.zeros((4*n+1,3+n))
        jac[0,:3] = -1.
        jac[1:,:3] = dq.reshape(-1,3)
        jac[1:,3:] = -np.repeat(np.eye(n),4,axis=0)
        return jac
    bounds = [(0,float(x)) for x in mask]+[(0,1)]*n
    w = np.array(mask,dtype=float)/len(active)
    verts = [ZERO]+[PURE[i] for i in active]
    best = (-float("inf"),None,0.)
    for init in (w,ZERO):
        q,_ = qualities(q0,g,h,init)
        result = minimize(objective,np.r_[init,q.min(1)],jac=True,method="SLSQP",bounds=bounds,
                          constraints=dict(type="ineq",fun=constraints,jac=derivative),
                          options=dict(ftol=5e-14,maxiter=400))
        # An approximate primal point is enough if the independently evaluated envelope is tight.
        x = np.clip(result.x[:3],0.,np.array(mask))
        x /= max(x.sum(),1.)
        q,dq = qualities(q0,g,h,x)
        value,tilt = ce(q.sum(1)/8+q.min(1)/2,p,risk)
        gap = supporting_gap(q,dq,x,verts,tilt)
        if value>best[0]:
            best = (value,x,gap)
        if gap<1e-9:
            break
    return best


def allocate(scenarios,p,risk):
    q0,g,h = [np.stack(rows) for rows in zip(*scenarios)]
    results = {m:optimize(q0,g,h,p,m,risk) for m in MASKS}
    answer = {}
    for prepaid in (False,True):
        domain = [FULL] if prepaid else MASKS
        score = lambda m:results[m][0]-fee(m,prepaid)
        m = max(domain,key=score)
        gap = max(score(k)+results[k][2] for k in domain)-score(m)
        answer[prepaid] = (m,results[m][1],float(gap))
    return answer,max(row[2] for row in results.values())


def model(options,target,sign):
    q0 = [float(quality(0,options[0][sign+1],target[0]))]
    g,h = [],[]
    for m,denom in enumerate(RANGE,1):
        x,y = options[m][0],target[m]
        z = options[m][1 if m==2 else 2]
        u = (y-x)/denom
        d = (z-x)/denom
        q0.append(1-(u@u)/len(x))
        g.append(2*(u@d)/len(x))
        h.append((d@d)/len(x))
    return np.array(q0),np.array(g),np.array(h)


def realize(options,mask,w,codec):
    check(np.all(w>=0) and np.all(w<=mask) and w.sum()<=1+1e-13,"allocation feasibility")
    updated = []
    for m,a in enumerate(w,1):
        x = options[m][0]
        d = options[m][1 if m==2 else 2]-x
        v = np.rint(x+a*d).astype(np.int64)
        if m==2:
            # Unchanged integer PCM values are preserved even at the negative endpoint.
            raw = codec.emit(m,(np.maximum(v,-32767)/32767).tolist())
            raw = raw[:44]+v.astype("<i2").tobytes()
        else:
            raw = codec.emit(m,(v/127.5-1).tolist())
        check(codec.decode(m,raw)[0] and np.array_equal(decode(m,raw),v),"codec")
        updated.append(raw)
    return updated


def study(bank,media,trained,out):
    start = time.monotonic()
    out.mkdir(mode=0o700)
    module, = (trained/"source").rglob("neural_media_codecs.py")
    bound(module.read_bytes(),CODEC)
    sys.path.insert(0,str(module.parent.resolve()))
    import neural_media_codecs as codec
    z = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    cases = json.loads(bound(z.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def fetch(r):
        return bound(z.read(r["name"]),r["sha256"])
    def get(i):
        return [decode(m,fetch(t)) for m,t in enumerate(cases[i]["targets"])]
    train = {i:get(i) for i in range(8,16)}
    opts,conf,e = [],[],[]
    for i,p in enumerate(cases):
        e.append(np.frombuffer(fetch(p["embedding"]),"<f4").astype(float))
        with zipfile.ZipFile(media/f"media_{i:02d}.zip") as pack:
            t = [[decode(m,pack.read(f"m{m}_v{k}")) for k in range(3)] for m in range(4)]
        texts,c = text_options(fetch(p["inputs"][0]),[r[0] for j,r in train.items() if i!=j])
        check(t[0]==list(texts),"public text")
        conf.append(c)
        opts.append(t)
    scenarios = {(i,s):model(opts[i],train[i],s) for i,s in product(train,(0,1))}
    shared,gap = allocate(list(scenarios.values()),np.ones(16)/16,1)
    choices = {}
    max_gap,check_count = gap,8
    for i,s in product(range(8),(0,1)):
        ids = list(product(train, (0,1) if opts[i][0][1]==opts[i][0][2] else (s,)))
        weights = np.array([exp(-np.square(e[i]-e[j]).sum()/4-64*(conf[i]-conf[j])**2)
                            for j,_ in ids])
        methods = dict(shared=shared)
        for method,risk in (("local",1),("neutral",0)):
            methods[method],gap = allocate([scenarios[t] for t in ids],weights/weights.sum(),risk)
            max_gap = max(max_gap,gap)
            check_count += 8
        for name,m,w in [("retain",(0,0,0),ZERO),("equal",FULL,np.ones(3)/3)]+[
                (n,tuple(map(int,r)),r) for n,r in zip(("image","audio","video"),PURE)]:
            methods[name] = {b:(m,w,0.) for b in (False,True)}
        for name,v in methods.items():
            for prepaid,(m,w,gap) in v.items():
                choices[i,s,prepaid,name] = (m,w,gap)
    for i in range(8):
        if opts[i][0][1]==opts[i][0][2]:
            for name,prepaid in product(methods,(False,True)):
                a,b = [choices[i,s,prepaid,name] for s in (0,1)]
                check(a[0]==b[0] and np.array_equal(a[1],b[1]),"public alias")
    write(out/"allocation.json",dump([[list(k),m,w.tolist(),v] for k,(m,w,v) in choices.items()]))
    library,applied = {},{}
    for key,(m,w,_) in choices.items():
        i,s,_,_ = key
        sig = i,tuple(w)
        if sig not in library:
            library[sig] = realize(opts[i],m,w,codec)
        applied[key] = library[sig]
    ready = time.monotonic()
    truth = {i:get(i) for i in range(8)}
    answer = {}
    rounding = 0.
    for prepaid in (False,True):
        obs,report = {},{}
        for name in methods:
            rows = []
            for i in range(8):
                rec = []
                for s in (0,1):
                    key = i,s,prepaid,name
                    m,w,lim = choices[key]
                    values = [opts[i][0][s+1]]+[decode(k,buf) for k,buf in enumerate(applied[key],1)]
                    qs = [float(quality(k,x,y)) for k,(x,y) in enumerate(zip(values,truth[i]))]
                    val = fsum(qs)/8+min(qs)/2
                    q0,g,h = model(opts[i],truth[i],s)
                    q = q0+np.r_[0,g*w-h*w**2]
                    rounding = max(rounding,abs(val-q.sum()/8-q.min()/2))
                    cost = float(fee(m,prepaid))
                    rec.append([val-cost,val,cost,*qs,*map(float,w),lim,float(any(m))])
                avg = np.mean(rec,axis=0)
                keys = ("ce","gross","fee","text","image","audio","video","w_image","w_audio",
                        "w_video","upper_gap","activated")
                row = {k:float(x) for k,x in zip(keys,avg)}
                row["ce"] = -log(fsum(exp(-r[0]) for r in rec)/2)
                row.update(valid=1.,nonempty=float(all(opts[i][0][1:])))
                rows.append(row)
            obs[name] = rows
            report[name] = summary(rows)
        answer["prepaid" if prepaid else "full_fee"] = dict(policies=report,
                contrasts={key:paired(obs[key],obs["local"]) for key in ("retain","shared","neutral","equal")})
    check(rounding<=sum(1/RANGE)/8+.5/min(RANGE)+1e-14,"rounding bound")
    return dict(results=answer,subproblems=check_count,max_continuous_gap=max_gap,
                max_abs_joint_rounding=rounding,distinct_sets=len(library),
                fit_decision_and_codec_s=ready-start,wall_s=time.monotonic()-start)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for k in ("bank","media","trained","out","result"):
        ap.add_argument(k,type=Path)
    a = ap.parse_args()
    r = study(a.bank,a.media,a.trained,a.out)
    with a.result.open("x") as f:
        print(json.dumps(r,sort_keys=True,indent=2,allow_nan=False),file=f)
