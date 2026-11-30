"""Reconstruct and independently replay the local handwriting experiments.

Dependencies: NumPy and SciPy. Run in a directory with the five pinned public
archives listed below. Set OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1.
"""
import gzip
import hashlib
import itertools
import json
import os
import struct
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from scipy.optimize import minimize

ROOT = Path(os.environ.get("HCSN_EDIT_DATA", "."))
SEEDS = (11,23,37,53,71,89,107,131,157,181,211,239)
WIDTH = 64
EYE = np.eye(10)
HASHES = {
    "optdigits.zip":"0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0",
    "train-images-idx3-ubyte.gz":"440fcabf73cc546fa21475e81ea370265605f56be210a4024d2ca8f203523609",
    "train-labels-idx1-ubyte.gz":"3552534a0a558bbed6aed32b30c495cca23d567ec52cac8be1a0730e8010255c",
    "t10k-images-idx3-ubyte.gz":"8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6",
    "t10k-labels-idx1-ubyte.gz":"f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6",
}


def source(name):
    p=ROOT/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==HASHES[name]
    return p


def optical():
    with zipfile.ZipFile(source("optdigits.zip")) as z:
        rows=[np.loadtxt(z.open("optdigits."+suffix),delimiter=",") for suffix in ("tra","tes")]
    return [(a[:,:-1].copy(),a[:,-1].astype(int)) for a in rows]


def mnist():
    bins=np.arange(8)*3.5
    px=np.arange(28)
    overlap=np.maximum(0,np.minimum(bins[:,None]+3.5,px+1)-np.maximum(bins[:,None],px))
    kernel=np.rint(2*overlap).astype(np.int16)
    splits=[]
    for portion in ("train","t10k"):
        labels=np.frombuffer(gzip.decompress(source(portion+"-labels-idx1-ubyte.gz").read_bytes()),np.uint8,offset=8)
        contents=gzip.decompress(source(portion+"-images-idx3-ubyte.gz").read_bytes())
        assert struct.unpack(">IIII",contents[:16])==(2051,len(labels),28,28)
        images=np.frombuffer(contents,np.uint8,offset=16).reshape(-1,28,28)
        reduced=np.concatenate([((kernel@batch.astype(np.int16))@kernel.T).reshape(len(batch),64)
                                for batch in np.array_split(images,96)])
        splits.append((reduced,labels.astype(int)))
    return splits


def bias(x):
    return np.column_stack((x,np.ones(len(x))))


def channels(x,bank,fam,grad=False):
    if fam=="raw":
        return x
    t=np.tanh(x@bank)
    z=1.3*t
    if fam=="prices":
        a=np.maximum(z,0)
        h=np.exp(-a)
        left,right=np.expm1(a)+np.expm1(-a),h
        if grad:
            dl,dr=(np.exp(a)-h)*(z>0),-h*(z>0)
    elif fam=="relu":
        left,right=np.maximum(z,0),np.maximum(-z,0)
        if grad:
            dl,dr=z>0,-(z<0).astype(float)
    elif fam=="margin":
        left,right=z,z*z
        if grad:
            dl,dr=np.ones_like(z),2*z
    else:
        raise ValueError(fam)
    h=bias(np.column_stack((left,right)))
    if not grad:
        return h
    rate=1.3*(1-t*t)
    return h,dl*rate,dr*rate


def ridge(h,target):
    cov=h.T@h
    cov.flat[::len(cov)+1]+=.5
    return solve(cov,h.T@target,assume_a="pos",check_finite=False)


def conjugate(h,target):
    rhs=h.T@target
    change=np.zeros_like(rhs)
    r=rhs.copy()
    inv=1/(np.sum(h*h,axis=0)[:,None]+.5)
    p=inv*r
    rz=(r*p).sum(0)
    limit=1e-9*np.maximum(np.linalg.norm(rhs,axis=0),1e-12)
    for i in range(500):
        active=np.linalg.norm(r,axis=0)>limit
        if not np.any(active):
            break
        hp=h.T@(h@p)+.5*p
        alpha=np.divide(rz,(p*hp).sum(0),out=np.zeros_like(rz),where=active)
        change+=p*alpha
        r-=hp*alpha
        z=inv*r
        new=(r*z).sum(0)
        ratio=np.divide(new,rz,out=np.zeros_like(rz),where=active)
        p=z+p*ratio
        rz=new
    return change


def joint(inputs,targets,b0,w0,fam):
    def cost(q):
        b=q[:b0.size].reshape(b0.shape)
        w=q[b0.size:].reshape(w0.shape)
        h,dl,dr=channels(inputs,b,fam,True)
        err=h@w-targets
        db,dw=b-b0,w-w0
        value=.5*((err*err).sum()+.5*((dw*dw).sum()+(db*db).sum()))
        grad_w=h.T@err+.5*dw
        gh=err@w[:-1].T
        grad_b=inputs.T@(gh[:,:WIDTH]*dl+gh[:,WIDTH:]*dr)+.5*db
        return value,np.r_[grad_b.ravel(),grad_w.ravel()]
    res=minimize(cost,np.r_[b0.ravel(),w0.ravel()],jac=True,method="L-BFGS-B",
                 options={"ftol":1e-11,"gtol":1e-6,"maxiter":200,"maxcor":10})
    return res.x[:b0.size].reshape(b0.shape),res.x[b0.size:].reshape(w0.shape),bool(res.success)


def fisher(x,pseudo):
    means=np.array([x[pseudo==c].mean(0) for c in range(10)])
    assert np.isfinite(means).all()
    centered=x-means[pseudo]
    cov=centered.T@centered/len(centered)
    cov.flat[::len(cov)+1]+=.25
    slopes=solve(cov,means.T,assume_a="pos",check_finite=False)
    lda=np.vstack((slopes,-.5*np.sum(slopes.T*means,1)))
    def pair(j,k):
        col=lda[:,j]-lda[:,k]
        return col/max(.25,np.std(centered@col[:-1]))
    pairs=np.column_stack([pair(j,k) for j,k in itertools.combinations(range(10),2)])
    return pairs,lda


def pulse(s):
    a=np.maximum(np.arcsinh(s),0)
    return .5*(np.expm1(a)+np.expm1(-a))-np.expm1(-a)


def trial(tr,te,seed,reverse,mini):
    x,y=tr
    xt,yt=te
    old=np.arange(5)+(5 if reverse else 0)
    new=np.setdiff1d(np.arange(10),old)
    rng=np.random.default_rng(seed)
    def sample(classes,n,available):
        return np.concatenate([rng.choice(available[y[available]==k],
                    min(n,np.sum(y[available]==k)),False) for k in classes])
    ids=np.arange(len(y))
    base=ids[np.isin(y,old)] if mini else sample(old,400,ids)
    inc,anc=sample(new,16,ids),sample(old,8,base)
    mu=x[base].mean(0)
    scale=np.sqrt(((x[base]-mu)**2).mean())
    norm=lambda a:bias((a-mu)/scale)
    bank=rng.normal(size=(65,WIDTH))/8
    tt=norm(xt)
    mask=np.isin(yt,old)
    def score(logits):
        correct=logits.argmax(1)==yt
        return {"old":float(correct[mask].mean()),"new":float(correct[~mask].mean()),
                "correct_sha256":hashlib.sha256(np.packbits(correct,bitorder="little").tobytes()).hexdigest()}
    models={}
    families=["prices","relu","margin","raw"] if mini else ["prices","relu"]
    for fam in rng.permutation(families):
        def predict(b,w):
            return np.concatenate([channels(chunk,b,fam)@w for chunk in np.array_split(tt,max(1,len(tt)//400))])
        t=time.perf_counter_ns()
        w0=ridge(channels(norm(x[base]),bank,fam),EYE[y[base]])
        parent_ms=(time.perf_counter_ns()-t)/1e6
        p0=predict(bank,w0)
        rec={"parent":{**score(p0),"fit_ms":parent_ms}}
        methods=["direct","iterative"] if mini else ["direct","joint","adapt","residual","lda"]
        if mini and fam!="raw":
            methods.append("joint")
        lsq={}
        for name in rng.permutation(methods):
            t=time.perf_counter_ns()
            xa=norm(x[anc])
            inputs=np.vstack((norm(x[inc]),xa))
            a0=channels(xa,bank,fam)@w0
            targets=np.vstack((EYE[y[inc]],a0))
            meta={}
            if name in ("direct","iterative","joint"):
                h=channels(inputs,bank,fam)
                b=bank
                error=targets-h@w0
                if name=="joint":
                    b,w,st=joint(inputs,targets,bank,w0,fam)
                    meta["converged"]=st
                else:
                    w=w0+(ridge(h,error) if name=="direct" else conjugate(h,error))
                ms=(time.perf_counter_ns()-t)/1e6
                logits=predict(b,w)
                if name in ("direct","iterative"):
                    lsq[name]=logits.copy()
            else:
                paired,linear=fisher(inputs[:,:-1],targets.argmax(1))
                if name=="lda":
                    ms=(time.perf_counter_ns()-t)/1e6
                    scores=tt@linear
                    logits=pulse(scores)-pulse(-scores)
                    meta["transport_error"]=float(np.max(np.abs(scores-logits)))
                    assert meta["transport_error"]<1e-9 and np.array_equal(scores.argmax(1),logits.argmax(1))
                else:
                    b=np.column_stack((paired,bank[:,:19]))
                    residual=targets if name=="adapt" else targets-channels(inputs,bank,fam)@w0
                    w=ridge(channels(inputs,b,fam),residual)
                    ms=(time.perf_counter_ns()-t)/1e6
                    logits=predict(b,w)
                    if name=="residual":
                        logits+=p0
            rec[name]={**score(logits),"fit_ms":ms,**meta}
        if mini:
            discrepancy=float(np.max(abs(lsq["direct"]-lsq["iterative"])))
            assert discrepancy<1e-6
            rec["solver_max_absolute"]=discrepancy
        models[fam]=rec
    return {"seed":seed,"old_classes":old.tolist(),"incoming":inc.tolist(),"anchors":anc.tolist(),"models":models}


def main():
    output={}
    for data in ["digits_subset","optdigits","mnist"]:
        tr,te=mnist() if data=="mnist" else optical()
        if data=="digits_subset":
            x,y=te
            train=[]; test=[]
            for k in range(10):
                idx=np.flatnonzero(y==k)
                cut=int(.7*len(idx))
                train.extend(idx[:cut]);test.extend(idx[cut:])
            tr=(x[train],y[train]);te=(x[test],y[test])
            assert set(map(bytes,tr[0])).isdisjoint(map(bytes,te[0]))
        records=[trial(tr,te,s,rev,data=="digits_subset") for s in SEEDS for rev in (False,True)]
        summary={}
        for fam,algs in records[0]["models"].items():
            summary[fam]={}
            for alg in algs:
                if alg=="solver_max_absolute":
                    summary[fam][alg]=max(t["models"][fam][alg] for t in records)
                    continue
                rows=[t["models"][fam][alg] for t in records]
                summary[fam][alg]={"new":float(np.mean([r["new"] for r in rows])),
                    "old":float(np.mean([r["old"] for r in rows])),
                    "median_ms":float(np.median([r["fit_ms"] for r in rows]))}
                if alg=="lda":
                    summary[fam][alg]["max_transport_error"]=max(r["transport_error"] for r in rows)
                if alg=="joint":
                    summary[fam][alg]["converged_count"]=sum(r["converged"] for r in rows)
        output[data]={"n_train":len(tr[1]),"n_test":len(te[1]),"trials":records,"summary":summary}
        Path("cpu_results.json").write_text(json.dumps(output,separators=(",",":"),allow_nan=False)+"\n")
        print(data, json.dumps(summary["prices"]), flush=True)


if __name__=="__main__":
    main()
