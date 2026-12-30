"""Split from a pen classifier into a static 8x8 image classifier without target labels."""
from pathlib import Path
import io
import json
import sys

import numpy as np
import scipy
from scipy.sparse import csr_matrix,diags,eye
from scipy.sparse.linalg import splu

from decode import check,digest,PenHead,HERE,recover,rasterize
from stem import attention,recurrent,fingerprint

SOURCES=("optical/PROTOCOL_ZH.md","optical/decode.py","optical/transfer.py","pen_cell.py",
         "stem.py","hia_theta.py","PEN_LOCK.json")
ARMS=("clock","raw","no_theta","reset","attention")


def identity():
    return {"source":{p:digest((HERE.parent/p).read_bytes()) for p in SOURCES},
            "numpy":np.__version__,"scipy":scipy.__version__}


def sensor(raw,n):
    # Drop final column before consuming or interpreting anything as a class.
    a=np.loadtxt(io.BytesIO(raw),delimiter=',',usecols=range(64),dtype=np.int32)
    check(a.shape==(n,64) and a.min()>=0 and a.max()<=16)
    return a.reshape(n,8,8)


def labels(raw,n):
    y=np.loadtxt(io.BytesIO(raw),delimiter=',',usecols=(64,),dtype=np.int32)
    check(y.shape==(n,) and set(y)==set(range(10)))
    return y


def unit(h):
    norm=np.linalg.norm(h,axis=1,keepdims=True)
    check(np.all(norm>1e-12))
    return h/norm


def embed(a,arm):
    # Equal geometry for both scan directions. Signal is intensity above or below image mean.
    x=a/16.
    x-=x.mean(axis=(1,2),keepdims=True)
    if arm=="raw":
        return unit(x.reshape(len(x),64))
    u=np.concatenate([x,x.transpose(0,2,1)])
    if arm=="attention":
        s=attention(u)
    else:
        z=np.concatenate([u,-u])*.6
        if arm=="reset":
            z=z.reshape(-1,1,8)
        f=recurrent(z,backend="f64",dt=2.,use_theta=arm!="no_theta")[0]
        plus,minus=np.split(f.reshape(2*len(u),8,-1),2)
        s=plus-minus
        if arm!="reset":
            s[:,1:,:8]-=np.exp(-1.5)*s[:,:-1,:8].copy()
    return unit(np.concatenate(np.split(s,2),2).reshape(len(x),-1))


def probability(v):
    e=np.exp((v-v.max(axis=1,keepdims=True))/.04)
    return e/e.sum(1,keepdims=True)


def scores(x,c,y):
    v=x@c.T
    return np.stack([v[:,y==j].max(1) for j in range(10)],1)


def graph(x):
    s=x@x.T
    np.fill_diagonal(s,-np.inf)
    ids=np.argsort(-s,axis=1,kind='stable')[:,:12]
    values=np.take_along_axis(s,ids,axis=1)
    check(np.isfinite(values).all())
    w=csr_matrix((np.exp((values-1.)/.04).ravel(),
                 (np.repeat(np.arange(len(x)),12),ids.ravel())),shape=s.shape)
    w=(w+w.T)*.5
    lap=diags(np.asarray(w.sum(axis=1)).ravel())-w
    return (eye(len(x))+(5/12)*lap).tocsc()


def build(x,c,y):
    b=probability(scores(x,c,y))
    m=graph(x)
    v=splu(m).solve(b)
    resid=float(abs(m@v-b).max())
    check(resid<1e-10 and v.min()>-1e-12 and abs(v.sum(1)-1).max()<1e-10)
    vf=v.astype('<f4')
    return b,vf,dict(coefficients=int(v.size),field_sha256=digest(vf.tobytes()),
          feature_width=int(x.shape[1]),maximum_residual=resid,edges_including_diagonal=m.nnz,
          worst_rounded_residual=float(abs(m@vf.astype(float)-b).max()),
          key_fingerprint=fingerprint(x,c,y))


def readout(a,c,y,x,b,v):
    seed=probability(scores(a,c,y))
    r=a@x.T
    ids=np.argsort(-r,axis=1,kind='stable')[:,:12]
    coeff=probability(np.take_along_axis(r,ids,axis=1))
    def transfer(table):
        return .25*seed+.75*(coeff[:,:,None]*table[ids]).sum(1)
    return seed,transfer(b),transfer(v)


def run(data,weights,save=None):
    check(identity()==json.loads((HERE/'LOCK.json').read_text()))
    raws=[(data/name).read_bytes() for name in ('optdigits.tra','optdigits.tes')]
    fit,query=[sensor(raw,n) for raw,n in zip(raws,(3823,1797))]
    results={}
    fields={}
    heads=json.loads((HERE.parent/"PEN_LOCK.json").read_text())["heads"]["paired"]
    old=[]
    faces={}
    for key,name in [("literal","paired_literal"),("inherited","paired")]:
        h=PenHead.load(weights/(name+".npz"))
        check(h.digest()==heads["authored" if key=="literal" else "deployed_research_copy"])
        pts,diags=recover(h)
        raster,y=rasterize(pts,h.labels)
        faces[key]=diags
        for arm in ARMS if key=="literal" else ["clock"]:
            x=embed(fit,arm)
            c=embed(raster,arm)
            a=embed(query,arm)
            base,v,report=build(x,c,y)
            prefix=key+"_"+arm
            fields[prefix]=report
            seed,simple,score=readout(a,c,y,x,base,v)
            for tag,values in (("seed",seed),("local",simple),("graph",score)):
                results[prefix+"_"+tag]=values.argmax(1)
            if prefix=="literal_clock":
                results["permuted_labels"]=(score.argmax(1)+1)%10
                if save:
                    with (save/"optical.npz").open("xb") as f:
                        np.savez_compressed(f,keys=x,prototypes=c,ids=y,field=v)
                    (save/"field.f32").write_bytes(v.tobytes())
                old.append(pts)
    # This check is diagnostic only. No authored pen geometry was used to make predictions.
    from pen_cell import prototypes
    err=float(abs(old[0]-prototypes(True)[0]).max())
    check(err<1e-12)
    # The first access to the target class columns is below.
    support=labels(raws[0],len(fit))
    target=labels(raws[1],len(query))
    d=fit.reshape(len(fit),-1).astype(float)
    q=query.reshape(len(query),-1).astype(float)
    results["supervised_xy_1nn"]=support[(2*q@d.T-(d*d).sum(1)).argmax(1)]
    main="literal_clock_graph"
    right=results[main]==target
    summary={}
    for k,value in results.items():
        ok=value==target
        summary[k]=dict(correct=int(ok.sum()),primary_only=int((right&~ok).sum()),
            other_only=int((ok&~right).sum()),class_correct=np.bincount(target[ok],minlength=10).tolist(),
            predictions=digest(value.astype('u1').tobytes()))
    controls=["literal_clock_seed","literal_clock_local"]+["literal_"+k+"_graph" for k in ARMS[1:]]
    return dict(arms=summary,primary=main,threshold_pass=all(summary[main]['correct']>summary[k]['correct'] for k in controls),
                controls=controls,test_counts=np.bincount(target).tolist(),n=len(target),
                reads=faces,roundtrip_error=err,fields=fields,data_sha256=[digest(raw) for raw in raws],
                authority="DENY_ALL")


if __name__=='__main__':
    if sys.argv[1:]==["identity"]:
        out=identity()
    else:
        out=run(*map(Path,sys.argv[1:]))
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))
