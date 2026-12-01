"""Costed all-layer direct selection and BP for the same native-price classifier."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits
from edit_sensitivity import hit, inverse_hit, target_matrix

SEEDS=(43003,45007,47017,50021,52027)
D,H,C,P=64,16,10,128
OUT_RIDGE,IN_RIDGE=.1,.01
BUDGETS=(32,128,400)


class Table:
    def __init__(self,prices):
        knots=np.linspace(.08,.80,1025)
        a,b=prices(knots)
        mid=np.array([a.mean(),b.mean()])
        span=np.array([np.ptp(a),np.ptp(b)])
        self.spline=CubicSpline(knots,(np.column_stack((a,b))-mid)/span,axis=0)
        self.slope=self.spline.derivative()
        probes=np.random.default_rng(73909).uniform(.08,.80,263)
        e,l,de,dl=prices(probes,True)
        self.price_error=float(np.max(abs(self.spline(probes)-(np.column_stack((e,l))-mid)/span)))
        self.slope_error=float(np.max(abs(self.slope(probes)-np.column_stack((de,dl))/span)))
        assert self.price_error<1e-8 and self.slope_error<1e-6

    def features(self,x,u,b,derivative=False):
        s=expit(x@u+b)
        m=.08+.72*s
        y=self.spline(m)
        if derivative:
            return y,self.slope(m)*(.72*s*(1-s))[:,:,None]
        return y


def first_fit(k,target):
    h=k.reshape(len(k),-1)
    m=h.mean(axis=0)
    y=target.mean(axis=0)
    h=h-m
    w=cho_solve(cho_factor(h.T@h+OUT_RIDGE*np.eye(h.shape[1])),h.T@(target-y))
    return w, y-m@w


def select(h,target):
    # Block pivoting supplies the exact incremental change in optimized training objective.
    raw=h.reshape(len(h),-1)
    k=raw-raw.mean(axis=0)
    y=target-target.mean(axis=0)
    gram=k.T@k+OUT_RIDGE*np.eye(k.shape[1])
    c=k.T@y
    keep=np.ones(P,dtype=bool)
    chosen=[]
    gains=[]
    for _ in range(H):
        ids=np.flatnonzero(keep)
        blocks=np.column_stack((2*ids,2*ids+1))
        diag=gram[blocks[:,:,None],blocks[:,None,:]]
        dual=np.linalg.solve(diag,c[blocks])
        gain=np.sum(c[blocks]*dual,axis=(1,2))
        j=int(np.argmax(gain)); idx=ids[j]; cols=blocks[j]
        chosen.append(int(idx)); gains.append(float(gain[j]))
        broad=gram[:,cols]
        gram=gram-broad@np.linalg.solve(diag[j],broad.T)
        c=c-broad@dual[j]
        keep[idx]=False
    return chosen,gains


def decode(v):
    i=D*H
    j=i+H
    k=j+2*H*C
    return v[:i].reshape(D,H),v[i:j],v[j:k].reshape(2*H,C),v[k:]


def pack(tup):
    return np.concatenate([x.ravel() for x in tup])


def obj_grad(v,table,x,y):
    u,b,w,off=decode(v)
    f,df=table.features(x,u,b,True)
    h=f.reshape(len(x),-1)
    r=h@w+off-y
    val=.5*((r*r).sum()+OUT_RIDGE*(w*w).sum()+IN_RIDGE*(u*u).sum())
    dh=(r@w.T).reshape(f.shape)
    dz=np.sum(dh*df,axis=2)
    return val, pack((x.T@dz+IN_RIDGE*u,dz.sum(axis=0),h.T@r+OUT_RIDGE*w,r.sum(axis=0)))


def split(y,rng):
    train,dev,test=[],[],[]
    for c in range(C):
        ids=rng.permutation(np.flatnonzero(y==c))
        train.extend(ids[:70]);dev.extend(ids[70:100]);test.extend(ids[100:])
    return [np.array(z) for z in (train,dev,test)]


def describe(v,table,x,y,yy,parts):
    u,b,w,off=decode(v)
    pred=table.features(x,u,b).reshape(len(x),-1)@w+off
    records={}
    for key,ids in zip(('train','dev','test'),parts):
        pv=pred[ids]
        records[key]=dict(acc=float((pv.argmax(axis=1)==yy[ids]).mean()),
                          inverse_mse=float(np.mean((pv-y[ids])**2)),
                          brier=float(np.mean((hit(pv)-target_matrix(yy[ids]))**2)))
    return records


def dataset(seed,ds):
    rng=np.random.default_rng(seed)
    inds=split(ds.target,rng)
    x=ds.data/16
    xt=x[inds[0]]
    x=(x-xt.mean(axis=0))/np.maximum(xt.std(axis=0),.10)
    return rng,inds,x


def experiment(seed,ds,prices):
    start=perf_counter()
    rng,parts,x=dataset(seed,ds)
    tr=parts[0]
    target=inverse_hit(target_matrix(ds.target))
    table=Table(prices)
    common=perf_counter()-start
    start=perf_counter()
    nr=P-45
    projection=rng.normal(size=(D,nr))
    projection/=np.linalg.norm(projection,axis=0)
    br=rng.normal(scale=.35,size=nr)
    random_time=perf_counter()-start
    cases=[]
    for name in ('random','supervised_select'):
        start=perf_counter()
        if name=='random':
            u=projection[:,:H]
            b=br[:H]
            raw=table.features(x[tr],u,b)
            ids=None; gains=None; supervised_count=0
        else:
            cent=np.array([x[tr][ds.target[tr]==i].mean(axis=0) for i in range(C)])
            pairs=np.array([(i,j) for i in range(C) for j in range(i+1,C)])
            dirs=(cent[pairs[:,0]]-cent[pairs[:,1]]).T
            dirs/=np.linalg.norm(dirs,axis=0)
            bc=-np.sum(.5*(cent[pairs[:,0]]+cent[pairs[:,1]])*dirs.T,axis=1)
            full=np.column_stack((projection,dirs))
            bias=np.r_[br,bc]
            feat=table.features(x[tr],full,bias)
            ids,gains=select(feat,target[tr])
            u=full[:,ids]; b=bias[ids];raw=feat[:,ids,:]
            supervised_count=int(np.count_nonzero(np.array(ids)>=nr))
        w,off=first_fit(raw,target[tr])
        init=pack((u,b,w,off))
        timing=common+random_time+(perf_counter()-start)
        initial_loss,grad=obj_grad(init,table,x[tr],target[tr])
        if name=='supervised_select':
            empty=.5*np.sum((target[tr]-target[tr].mean(axis=0))**2)
            recon=empty-.5*sum(gains)+.5*IN_RIDGE*H
            assert abs(initial_loss-recon)<1e-7
        # Independent directional check verifies the matrix and spline chain rule together.
        v=np.random.default_rng(93207).normal(size=init.size)
        v/=np.linalg.norm(v)
        h=1e-5
        slope=(obj_grad(init+h*v,table,x[tr],target[tr])[0]-
               obj_grad(init-h*v,table,x[tr],target[tr])[0])/(2*h)
        err=abs(slope-grad@v)
        assert err<1e-5
        snapshots={0:(init.copy(),timing)}
        started=perf_counter(); counter=0
        def callback(v):
            nonlocal counter
            counter+=1
            if counter in BUDGETS:
                snapshots[counter]=(v.copy(),timing+perf_counter()-started)
        result=minimize(lambda v:obj_grad(v,table,x[tr],target[tr]),init,jac=True,
                        method='L-BFGS-B',callback=callback,
                        options=dict(maxiter=max(BUDGETS),ftol=1e-14,gtol=1e-7,maxls=40))
        end=timing+perf_counter()-started
        for budget in BUDGETS:
            if budget not in snapshots:
                assert counter<budget
                snapshots[budget]=(result.x.copy(),end)
        for budget,(v,seconds) in sorted(snapshots.items()):
            cases.append(dict(initialization=name,bp_budget=budget,steps=min(counter,budget),
                              total_training_s=seconds,objective=float(obj_grad(v,table,x[tr],target[tr])[0]),
                              **describe(v,table,x,target,ds.target,parts)))
        cases[-1].update(selection_indices=ids,exact_gains=gains,chosen_centroid_directions=supervised_count,
                         directional_derivative_abs_error=float(err))
    return dict(seed=seed,test_size=len(parts[-1]),train_size=len(tr),dev_size=len(parts[1]),
                price_error=table.price_error,slope_error=table.slope_error,rows=cases)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    parser.add_argument('--output',type=Path,default=Path('from_scratch_results.json'))
    args=parser.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    data=load_digits()
    results=[]
    with threadpool_limits(limits=1):
        for seed in SEEDS:
            results.append(experiment(seed,data,prices))
            print(f'Completed all endpoints for seed {seed}.',flush=True)
    args.output.write_text(json.dumps(dict(seeds=SEEDS,parameters=D*H+H+2*H*C+C,
                         readout_and_hidden=2*H*C+C+D*H+H,rows=results),indent=2,allow_nan=False)+'\n')
