"""Forward and reverse training costs to prespecified held-validation quality."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from edit_sensitivity import inverse_hit, target_matrix
from select_neurons import (C,D,H,OUT_RIDGE,P,Table,dataset,decode,first_fit,obj_grad,pack)

SEEDS=(55001,57037,59009,61001,63029)
LEVELS=(.90,.93,.95,.97)
DIRECT_EVAL={1,2,4,8,12,16}
BP_EVAL={0,1,2,4,8,12,16,24,32,48,64}
NAMES=('direct_centroid','direct_fisher','bp_random','bp_after_fisher','linear_discriminant')


def mean_directions(x,y,fisher):
    cent=np.array([x[y==i].mean(axis=0) for i in range(C)])
    pairs=np.array([(i,j) for i in range(C) for j in range(i+1,C)])
    mids=.5*(cent[pairs[:,0]]+cent[pairs[:,1]])
    diff=(cent[pairs[:,0]]-cent[pairs[:,1]]).T
    dirs=diff/np.linalg.norm(diff,axis=0)
    all_d=[dirs];all_b=[-np.sum(mids*dirs.T,axis=1)]
    if fisher:
        wc=x-cent[y]
        scatter=wc.T@wc/len(x)
        f=cho_factor(scatter+.1*scatter.trace()/x.shape[1]*np.eye(x.shape[1]))
        contrast=cho_solve(f,diff)
        contrast/=np.linalg.norm(contrast,axis=0)
        all_d.append(contrast);all_b.append(-np.sum(mids*contrast.T,axis=1))
    return np.column_stack(all_d),np.concatenate(all_b)


def greedy_steps(h,target):
    raw=h.reshape(len(h),-1)
    x=raw-raw.mean(0); y=target-target.mean(0)
    a=x.T@x+OUT_RIDGE*np.eye(2*P); c=x.T@y
    keep=np.ones(P,dtype=bool); ids=[]
    for _ in range(H):
        remaining=np.flatnonzero(keep)
        blocks=np.column_stack((2*remaining,2*remaining+1))
        diag=a[blocks[:,:,None],blocks[:,None,:]]
        dual=np.linalg.solve(diag,c[blocks])
        j=int(np.argmax(np.sum(c[blocks]*dual,axis=(1,2))))
        cols=blocks[j]; index=remaining[j]
        ids.append(int(index));keep[index]=False
        broad=a[:,cols]
        a=a-broad@np.linalg.solve(diag[j],broad.T)
        c=c-broad@dual[j]
        yield ids.copy()


def run_method(method,seed,ds,prices,prepare=dataset):
    start=perf_counter()
    rng,parts,x=prepare(seed,ds)
    tr,dev,test=parts
    y=ds.target
    target=inverse_hit(target_matrix(y[tr]))
    snaps=[]
    if method=='linear_discriminant':
        cent=np.array([x[tr][y[tr]==i].mean(0) for i in range(C)])
        wc=x[tr]-cent[y[tr]]; scatter=wc.T@wc/len(tr)
        w=cho_solve(cho_factor(scatter+.1*scatter.trace()/D*np.eye(D)),cent.T)
        ofs=-.5*np.sum(cent*w.T,axis=1)
        dev_acc=float(((x[dev]@w+ofs).argmax(1)==y[dev]).mean())
        wall=perf_counter()-start
        test_acc=float(((x[test]@w+ofs).argmax(1)==y[test]).mean())
        return dict(method=method,records=[dict(step=0,dev=dev_acc,time=wall,test=test_acc)])
    table=Table(prices)
    wr=rng.normal(size=(D,83))
    wr/=np.linalg.norm(wr,axis=0)
    br=rng.normal(scale=.35,size=83)
    def record(u,b,w,off,step):
        h=table.features(x[dev],u,b).reshape(len(dev),-1)
        acc=float(((h@w+off).argmax(1)==y[dev]).mean())
        snaps.append((u.copy(),b.copy(),w.copy(),off.copy(),step,acc,perf_counter()-start))
    if method=='bp_random':
        u,b=wr[:,:H],br[:H]
        w,off=first_fit(table.features(x[tr],u,b),target)
    else:
        fisher=method!='direct_centroid'
        sup,bs=mean_directions(x[tr],y[tr],fisher)
        n_rand=P-sup.shape[1]
        directions=np.column_stack((wr[:,:n_rand],sup));bias=np.r_[br[:n_rand],bs]
        raw=table.features(x[tr],directions,bias)
        for ids in greedy_steps(raw,target):
            n=len(ids)
            if n in DIRECT_EVAL and (method!='bp_after_fisher' or n==H):
                u,b=directions[:,ids],bias[ids]
                w,off=first_fit(raw[:,ids,:],target)
                if method!='bp_after_fisher':
                    record(u,b,w,off,n)
    if method.startswith('bp'):
        v=pack((u,b,w,off))
        record(u,b,w,off,0)
        step=0
        def cb(current):
            nonlocal step
            step+=1
            if step in BP_EVAL:
                record(*decode(current),step)
        fit=minimize(lambda v:obj_grad(v,table,x[tr],target),v,jac=True,method='L-BFGS-B',callback=cb,
                     options=dict(maxiter=64,ftol=1e-14,gtol=1e-7,maxls=40))
        if step not in BP_EVAL:
            record(*decode(fit.x),step)
    records=[]
    for u,b,w,off,step,acc,wall in snaps:
        h=table.features(x[test],u,b).reshape(len(test),-1)
        test_acc=float(((h@w+off).argmax(1)==y[test]).mean())
        records.append(dict(step=step,dev=acc,time=wall,test=test_acc))
    return dict(method=method,records=records)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    p.add_argument('--output',type=Path,default=Path('matched_time_results.json'))
    args=p.parse_args()
    sys.path.insert(0,str(args.price_dir.resolve()))
    from native_graph import prices
    data=load_digits(); all_rows=[]
    with threadpool_limits(limits=1):
        for i,seed in enumerate(SEEDS):
            for method in np.roll(list(NAMES),i):
                rec=run_method(method,seed,data,prices)
                rows=rec['records']
                rec['first']={str(l):next((row for row in rows if row['dev']>=l),None) for l in LEVELS}
                all_rows.append(dict(seed=seed,**rec))
    args.output.write_text(json.dumps(dict(seeds=SEEDS,levels=LEVELS,records=all_rows),
                                     indent=2,allow_nan=False)+'\n')
    print(f'Completed {len(all_rows)} cold method/seed evaluations.')
