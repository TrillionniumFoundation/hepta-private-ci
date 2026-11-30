"""Exact quadratic boundary networks for class-incremental handwritten recognition."""
import bz2
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular

from cpu_replay import ROOT, SEEDS, WIDTH, EYE, bias, channels, joint, mnist, optical, pulse, ridge

GRID=(0.0,.25,.5,.75,1.0)


def usps():
    out=[]
    for name,checksum in [("usps.bz2","ec16c51db3855ca6c91edd34d0e9b197"),
                          ("usps.t.bz2","8ea070ee2aca1ac39742fdd1ef5ed118")]:
        contents=(ROOT/name).read_bytes()
        assert hashlib.md5(contents).hexdigest()==checksum
        x=[]; labels=[]
        for line in bz2.decompress(contents).splitlines():
            fields=line.split()
            labels.append(int(fields[0])-1)
            pairs=[w.split(b":") for w in fields[1:]]
            assert [int(p[0]) for p in pairs]==list(range(1,257))
            raw=np.array([float(p[1]) for p in pairs]).reshape(8,2,8,2)
            x.append(raw.mean((1,3)).ravel())
        out.append((np.array(x),np.array(labels)))
        assert set(labels)==set(range(10))
    return out


def moments(x,label):
    means=np.array([x[label==k].mean(0) for k in range(10)])
    assert np.isfinite(means).all()
    residual=x-means[label]
    pooled=residual.T@residual/len(x)
    factors=[]
    for k in range(10):
        dx=residual[label==k]
        _,s,vt=np.linalg.svd(dx,full_matrices=False)
        keep=s>max(s[0],1.)*1e-11
        factors.append(s[keep,None]*vt[keep]/np.sqrt(len(dx)))
    return means,pooled,factors


def fit_stats(stats,rho):
    means,pooled,factors=stats
    common=(1-rho)*pooled+.25*np.eye(pooled.shape[0])
    solver=cho_factor(common)
    slopes=cho_solve(solver,means.T)
    offset=-.5*(means*slopes.T).sum(1)
    layers=[]
    if rho:
        for k,f in enumerate(factors):
            u=np.sqrt(rho)*f
            w=cho_solve(solver,u.T).T
            chol=np.linalg.cholesky(np.eye(len(u))+w@u.T)
            layers.append(solve_triangular(chol,w,lower=True))
            offset[k]-=np.log(np.diag(chol)).sum()
    return slopes,offset,means,layers


def square_transport(z):
    def active(s):
        a=np.maximum(2*np.arcsinh(s/2),0.)
        return np.expm1(a)+np.expm1(-a)
    return active(z)+active(-z)


def scores(x,model,curve=False):
    w,b,means,layers=model
    linear=x@w+b
    result=pulse(linear)-pulse(-linear) if curve else linear
    for k,direction in enumerate(layers):
        z=(x-means[k])@direction.T
        sq=square_transport(z) if curve else z*z
        result[:,k]+=.5*sq.sum(1)
    return result


def oracle(x,stats,rho):
    means,pooled,factors=stats
    cov=(1-rho)*pooled+.25*np.eye(pooled.shape[0])
    cols=[]
    for k,f in enumerate(factors):
        local=cov+rho*f.T@f
        c=np.linalg.cholesky(local)
        whitened=solve_triangular(c,(x-means[k]).T,lower=True)
        cols.append(-.5*np.sum(whitened**2,axis=0)-np.log(np.diag(c)).sum())
    return np.column_stack(cols)


def select(x,label):
    fold=np.empty(len(x),int)
    for k in range(10):
        idx=np.flatnonzero(label==k)
        assert len(idx)>=4
        fold[idx]=np.arange(len(idx))%4
    correct=np.zeros((len(GRID),10),int)
    for i in range(4):
        seen=fold!=i
        st=moments(x[seen],label[seen])
        for j,rho in enumerate(GRID):
            pred=scores(x[~seen],fit_stats(st,rho)).argmax(1)
            truth=label[~seen]
            correct[j]+=np.bincount(truth[pred==truth],minlength=10)
    acc=(correct/np.bincount(label,minlength=10)).mean(1)
    return GRID[np.argmax(acc)],acc.tolist()


def trial(train,test,seed,rev):
    x,y=train; xt,yt=test
    old=np.arange(5)+(5 if rev else 0)
    new=np.setdiff1d(np.arange(10),old)
    rng=np.random.default_rng(seed)
    ids=np.arange(len(x))
    def sample(labels,n,avail):
        return np.concatenate([rng.choice(avail[y[avail]==c],min(n,np.sum(y[avail]==c)),False) for c in labels])
    base=sample(old,400,ids)
    inc,anc=sample(new,16,ids),sample(old,8,base)
    mu=x[base].mean(0); scale=np.sqrt(((x[base]-mu)**2).mean())
    norm=lambda raw:bias((raw-mu)/scale)
    bank=rng.normal(size=(65,WIDTH))/8
    w0=ridge(channels(norm(x[base]),bank,"prices"),EYE[y[base]])
    testx=norm(xt)
    oldmask=np.isin(yt,old)
    def score(log):
        ok=log.argmax(1)==yt
        return {"old":float(ok[oldmask].mean()),"new":float(ok[~oldmask].mean()),
                "correct_sha256":hashlib.sha256(np.packbits(ok,bitorder="little").tobytes()).hexdigest()}
    result={}
    for name in rng.permutation(["lda","half","cv","joint"]):
        start=time.perf_counter_ns()
        xn,xa=norm(x[inc]),norm(x[anc])
        inp=np.vstack((xn,xa))
        target=np.vstack((EYE[y[inc]],channels(xa,bank,"prices")@w0))
        if name=="joint":
            b,w,success=joint(inp,target,bank,w0,"prices")
            ms=(time.perf_counter_ns()-start)/1e6
            log=np.concatenate([channels(z,b,"prices")@w for z in np.array_split(testx,max(1,len(testx)//400))])
            result[name]={**score(log),"fit_ms":ms,"converged":success}
            continue
        labels=target.argmax(1)
        xx=inp[:,:-1]
        rho=0. if name=="lda" else .5
        val=[]
        if name=="cv":
            rho,val=select(xx,labels)
        stats=moments(xx,labels)
        model=fit_stats(stats,rho)
        ms=(time.perf_counter_ns()-start)/1e6
        curve=scores(testx[:,:-1],model,True)
        direct=oracle(testx[:,:-1],stats,rho)
        # Center against class zero to remove the canceled common quadratic.
        diff=(curve-curve[:,:1])-(direct-direct[:,:1])
        err=float(np.max(np.abs(diff)))
        flips=int(np.sum(curve.argmax(1)!=direct.argmax(1)))
        assert err<1e-8 and flips==0
        result[name]={**score(curve),"fit_ms":ms,"rho":rho,"validation_accuracy":val,
                      "max_centered_score_difference":err,"oracle_disagreements":flips,
                      "quadratic_cells":2*sum(len(a) for a in model[-1])}
    return {"seed":seed,"old_classes":old.tolist(),"incoming":inc.tolist(),"anchors":anc.tolist(),"methods":result}


def main():
    output={}
    summary={}
    for name,loader in [("optdigits",optical),("mnist",mnist),("usps",usps)]:
        tr,te=loader()
        rows=[trial(tr,te,seed,rev) for seed in SEEDS for rev in (False,True)]
        s={}
        for method in ("lda","half","cv","joint"):
            m=[r["methods"][method] for r in rows]
            s[method]={k:float(np.mean([v[k] for v in m])) for k in ("new","old")}
            s[method]["median_fit_ms"]=float(np.median([v["fit_ms"] for v in m]))
            if method!="joint":
                s[method]["max_score_error"]=max(v["max_centered_score_difference"] for v in m)
                s[method]["max_quadratic_cells"]=max(v["quadratic_cells"] for v in m)
                s[method]["rho_counts"]={str(r):sum(v["rho"]==r for v in m) for r in GRID}
                control=[v["methods"]["joint"] for v in rows]
                s[method]["simultaneous_within_1pp_joint"]=sum(
                    all(v[k]>=b[k]-.01 for k in ("new","old")) for v,b in zip(m,control))
        output[name]={"n_train":len(tr[1]),"n_test":len(te[1]),"trials":rows}
        summary[name]=s
        Path("quadratic_results.json").write_text(json.dumps(output,separators=(",",":"),allow_nan=False)+"\n")
        Path("quadratic_summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
        print(name,json.dumps(s),flush=True)


if __name__=="__main__":
    main()
