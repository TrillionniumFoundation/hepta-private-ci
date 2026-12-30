"""Add a label-prior constraint to image readout. No changes to original checkpoints."""
from pathlib import Path
import sys
import json
import numpy as np
from scipy.sparse.linalg import splu
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/"optical"))
import transfer as t
from decode import PenHead,check,digest,recover,rasterize
from stem import fingerprint


def project(logits,prior=None):
    check(logits.ndim==2 and np.isfinite(logits).all())
    if prior is None:
        prior=np.ones(logits.shape[1])/logits.shape[1]
    check(np.isfinite(prior).all() and np.min(prior)>0 and abs(sum(prior)-1.)<1e-12)
    offset=np.zeros_like(prior)
    for step in range(513):
        p=t.probability(logits+offset)
        mass=p.mean(0)
        residual=float(abs(mass-prior).max())
        if residual<1e-11:
            return offset,p,step,residual
        if step<512:
            offset+=.04*np.log(prior/mass)
            offset-=offset.mean()
    raise ValueError("unconverged class marginals")


def templates(weights,k):
    d=json.loads((ROOT/'optical'/'RESULTS.json').read_text())
    head=PenHead.load(weights/('paired_literal.npz' if k=="literal" else 'paired.npz'))
    check(head.digest()==d['reads'][k]['source'])
    pts,_=recover(head)
    return rasterize(pts,head.labels)


def data(root):
    check(t.identity()==json.loads((ROOT/'optical'/'LOCK.json').read_text()))
    d=json.loads((ROOT/'optical'/'RESULTS.json').read_text())
    raw=[(root/name).read_bytes() for name in ('optdigits.tra','optdigits.tes')]
    check([digest(b) for b in raw]==d['data_sha256'])
    return [t.sensor(b,n) for b,n in zip(raw,[3823,1797])]


def neighbors(q,x,mask_self=False):
    z=q@x.T
    if mask_self:
        check(z.shape[0]==z.shape[1])
        np.fill_diagonal(z,-np.inf)
    indices=np.argsort(-z,axis=1,kind='stable')[:,:12]
    return indices,t.probability(np.take_along_axis(z,indices,axis=1))


def fitted(x,centers,ids,solve):
    logits=t.scores(x,centers,ids)
    b,r,steps,err=project(logits)
    old=t.probability(logits)
    v=solve.solve(np.column_stack([old,r])).astype('<f4')
    return b,v[:,:10].copy(),v[:,10:].copy(),dict(steps=steps,residual=err,initial_mass=old.mean(0).tolist(),
            bias=b.tolist(),keys_sha256=fingerprint(x,centers,ids),v_sha256=digest(v[:,10:].tobytes()))


def predict(neighborhood,scores,bias,v):
    ids,coeff=neighborhood
    return .25*t.probability(scores+bias)+.75*(coeff[:,:,None]*v[ids]).sum(1)


def compare(y,a,b):
    a,b=a.argmax(1),b.argmax(1)
    old=a==y
    new=b==y
    return dict(n=len(y),before=int(sum(old)),after=int(sum(new)),
                repaired=int(sum(new&~old)),regressions=int(sum(old&~new)),
                old_by_class=np.bincount(y[old],minlength=10).tolist(),
                new_by_class=np.bincount(y[new],minlength=10).tolist(),
                predictions=digest(b.astype("u1").tobytes()))


def diagnose(root,weights):
    fit,queries=data(root)
    y=t.labels((root/'optdigits.tes').read_bytes(),1797)
    known=json.loads((ROOT/'optical'/'COMPARE.json').read_text())
    sources=[(k,*templates(weights,k)) for k in ("literal","inherited")]
    output={}
    for arm in t.ARMS:
        x=t.embed(fit,arm)
        q=t.embed(queries,arm)
        linear=splu(t.graph(x))
        neighbors_q=neighbors(q,x)
        for j,(k,imgs,ids) in enumerate(sources):
            c=t.embed(imgs,arm)
            b,old,v,stats=fitted(x,c,ids,linear)
            logits=t.scores(q,c,ids)
            a=predict(neighbors_q,logits,0,old)
            u=predict(neighbors_q,logits,b,v)
            scenario=compare(y,a,u)
            check(scenario["before"]==known["arms"][arm]["correct"]["graph"][j])
            seed=t.probability(logits)
            seed_new=t.probability(logits+b)
            skew=y==8
            stats.update(graph=scenario,seed=compare(y,seed,seed_new),
                         class_8_only=compare(y[skew],a[skew],u[skew]))
            output[k+"_"+arm]=stats
    return dict(arms=output,posthoc=True,adopted=False)


if __name__=='__main__':
    print(json.dumps(diagnose(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
