"""Global one-coordinate fit of an actual quantized He–Xiong price-port network."""
import argparse
import hashlib
import io
import json
import platform
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.special import expit, logit
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finite_link import RANGE, cuts, price

SEEDS = (202,303,404)
WIDTH = 16
ARCHIVE_SHA = "1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"


def table():
    edges = cuts("equity",2)
    mid = (edges[:-1]+edges[1:])/2
    values = []
    for channel in ("equity","credit"):
        p0 = price(channel,0.)
        spread = abs(price(channel,RANGE)-p0)
        values.append([(price(channel,x)-p0)/spread for x in mid])
    return logit(edges[1:-1]/RANGE), logit(mid/RANGE), np.array(values).T


def source(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=ARCHIVE_SHA:
        raise ValueError("UCI archive digest")
    with zipfile.ZipFile(archive) as f:
        train,test = [np.loadtxt(io.BytesIO(f.read("pendigits."+s)),delimiter=",") for s in ("tra","tes")]
    return train[:,:-1], train[:,-1].astype(int), test[:,:-1], test[:,-1].astype(int)


def ridge(h,y):
    mean,z = h.mean(0), y.mean(0)
    a = h-mean
    w = np.linalg.solve(a.T@a+np.eye(a.shape[1]),a.T@(y-z))
    return w,z-mean@w


def blocks(z,b,t):
    c,_,v=t
    return v[np.searchsorted(c,z+b,side="right")]


def projected(xtrain, xtest, seed):
    mean,scale=xtrain.mean(0),xtrain.std(0)
    q=np.random.default_rng(seed).normal(size=(xtrain.shape[1],WIDTH))
    q/=np.linalg.norm(q,axis=0)
    return ((xtrain-mean)/scale)@q, ((xtest-mean)/scale)@q


def crossings(z,c):
    all_knots=c[None,:]-z[:,None]
    row, level=np.where((all_knots > -2) & (all_knots <= 2))
    x=all_knots[row,level]
    order=np.argsort(x,kind="stable")
    x,row,level=x[order],row[order],level[order]
    ends=np.flatnonzero(np.r_[x[1:]!=x[:-1],True]) if len(x) else np.array([],int)
    return x[ends],row,level,ends


def choose_bias(info,prior,other,y,code_scores):
    """Right-continuous thresholds. Evaluate after all equal crossings atomically."""
    knots,rows,levels,ends=info
    if not len(knots):
        return prior
    delta=np.diff(code_scores,axis=0)
    jump=2*np.einsum("ij,ij->i",other[rows]-y[rows],delta[levels])
    jump+=np.diff(np.einsum("ij,ij->i",code_scores,code_scores))[levels]
    costs=np.r_[0.,np.cumsum(jump)[ends]]
    best=costs.min()
    previous=np.searchsorted(knots,prior,side="right")
    if costs[previous]-best <= 1e-10:
        return prior
    k=int(costs.argmin())
    left=-2. if k==0 else knots[k-1]
    right=2. if k==len(knots) else knots[k]
    return (left+right)/2


def coordinate(z, b, y, h, w, intercept, plans, t):
    pred=h.reshape(len(z),-1)@w+intercept
    value=t[2]
    for j in range(WIDTH):
        pair=w[2*j:2*j+2]
        other=pred-h[:,j]@pair
        b[j]=choose_bias(plans[j],b[j],other,y,value@pair)
        h[:,j]=value[np.searchsorted(t[0],z[:,j]+b[j],side="right")]
        pred=other+h[:,j]@pair


def eval_row(h, w, intercept, y):
    score=h.reshape(len(h),-1)@w+intercept
    return int(np.sum(score.argmax(1)==y))


def run(x,y,xv,yv,seed,method):
    start=time.perf_counter()
    c0=time.process_time()
    t=table()
    z,zv=projected(x,xv,seed)
    b=np.zeros(WIDTH)
    target=np.eye(10)[y]
    h=blocks(z,b,t)
    w,bi=ridge(h.reshape(len(y),-1),target)
    plans=None
    if method=="sweep":
        plans=[crossings(col,t[0]) for col in z.T]
    m,v=np.zeros(WIDTH),np.zeros(WIDTH)
    eval_wall=eval_cpu=0.
    records=[]
    prior_loss=None
    for epoch in range(1+(4 if method=="sweep" else 100)):
        if epoch:
            if method=="sweep":
                coordinate(z,b,target,h,w,bi,plans,t)
            else:
                score=h.reshape(len(y),-1)@w+bi
                error=(score-target)@w.T
                pos=z+b
                seg=np.clip(np.searchsorted(t[1],pos)-1,0,len(t[1])-2)
                slopes=np.diff(t[2],axis=0)/np.diff(t[1])[:,None]
                # Flat outside the outer interpolation nodes.
                slopes_used=slopes[seg]*((pos>t[1][0])&(pos<t[1][-1]))[:,:,None]
                grad=2*np.mean(np.sum(error.reshape(-1,WIDTH,2)*slopes_used,axis=2),axis=0)
                m=.9*m+.1*grad
                v=.999*v+.001*grad**2
                b=np.clip(b-.03*(m/(1-.9**epoch))/(np.sqrt(v/(1-.999**epoch))+1e-8),-2,2)
                h=blocks(z,b,t)
            w,bi=ridge(h.reshape(len(y),-1),target)
        if (method=="sweep" or epoch in (0,1,5,10,25,50,100)):
            ws,cs=time.perf_counter(),time.process_time()
            res=h.reshape(len(y),-1)@w+bi-target
            loss=float((np.square(res).sum()+np.square(w).sum())/len(y))
            records.append(dict(step=epoch,train_objective=loss,
                fit_wall=ws-start-eval_wall,fit_cpu=cs-c0-eval_cpu,
                eval_correct=eval_row(blocks(zv,b,t),w,bi,yv),eval_n=len(yv),bias=b.tolist()))
            eval_wall+=time.perf_counter()-ws
            eval_cpu+=time.process_time()-cs
            if method=="sweep" and prior_loss is not None:
                assert loss <= prior_loss+1e-10
            prior_loss=loss
    return records


def controls(x,y,xv,yv,seed):
    z,zv=projected(x,xv,seed)
    target=np.eye(10)[y]
    w,b=ridge((x-x.mean(0))/x.std(0),target)
    raw=eval_row((xv-x.mean(0))/x.std(0),w,b,yv)
    # Evaluate reference prices directly. The hard-cell speed tests only need four rows.
    v=np.concatenate([z,zv])
    margin=RANGE*expit(v.ravel())
    data=[]
    for channel in ("equity","credit"):
        p0=price(channel,0)
        d=abs(price(channel,RANGE)-p0)
        data.append(np.fromiter(((price(channel,a)-p0)/d for a in margin),float,count=len(margin)))
    h=np.stack(data,axis=-1).reshape(len(v),-1)
    w,b=ridge(h[:len(x)],target)
    return dict(raw_ridge_correct=raw,continuous_pair_correct=eval_row(h[len(x):],w,b,yv),n=len(yv))


def verify():
    rng=np.random.default_rng(201)
    c,_,v=table()
    worst=0.
    for k in range(8):
        z=np.round(rng.normal(size=21),1)
        other=rng.normal(size=(len(z),3))
        y=rng.normal(size=other.shape)
        score=v@rng.normal(size=(2,3))
        info=crossings(z,c)
        b=choose_bias(info,0.,other,y,score)
        edges=np.unique(np.r_[-2.,info[0],2.])
        cand=np.r_[(edges[:-1]+edges[1:])/2.,2.]
        def obj(b):
            return np.square(other+score[np.searchsorted(c,z+b,side="right")]-y).sum()
        gap=obj(b)-min(map(obj,cand))
        worst=max(gap,worst)
    assert worst<1e-7
    return worst


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("archive",type=Path)
    a.add_argument("output",type=Path)
    args=a.parse_args()
    begin=time.perf_counter()
    x,y,xt,yt=source(args.archive)
    tr,dev=train_test_split(np.arange(len(y)),test_size=.2,stratify=y,random_state=512)
    s=time.perf_counter()
    table()
    out=dict(archive=ARCHIVE_SHA,training=len(y),test=len(yt),table_seconds=time.perf_counter()-s,
             check=verify(),cpu=platform.processor(),python=platform.python_version(),numpy=np.__version__,runs=[])
    for name,a,b,v,u in [("dev",x[tr],y[tr],x[dev],y[dev]),("test",x,y,xt,yt)]:
        for i,seed in enumerate(SEEDS):
            for method in (("adam","sweep") if i%2==1 else ("sweep","adam")):
                out["runs"].append(dict(split=name,seed=seed,method=method,checkpoints=run(a,b,v,u,seed,method)))
            out["runs"].append(dict(split=name,seed=seed,method="controls",outcome=controls(a,b,v,u,seed)))
            args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    out["process_wall_including_controls_evaluation"]=time.perf_counter()-begin
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
