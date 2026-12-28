"""Deterministic group selection for the two stationary-contact recurrent layers."""
from flow.paired import load, risk
from flow.kernel import lag, inverse, flow, ridge, readout, forward
import argparse
import csv
import hashlib
import time
from pathlib import Path
import numpy as np
from scipy.linalg import eigh

WIDTH = 24
GAIN = 1.5
PENS = (1.e-5,1.e-4,.001,.003,.01,.03,.1)
HERE = Path(__file__).resolve().parent


def directions(x,y):
    """Current-frame directions from class means and temporal scatter."""
    n,t,d=x.shape
    scale=np.maximum(x.std((0,1)),1e-6)
    z=x / scale
    means=z.mean(1)
    # Mean contrasts and one ridge direction for every class.
    mu=ridge(np.c_[means,np.ones(n)], y,.003)[:-1]
    dirs=[np.eye(d),mu]
    labels=y.argmax(1)
    for samples in (z-means[:,None], np.diff(z,axis=1), (means-means.mean(0))[:,None]):
        cov=samples.swapaxes(1,2) @ samples / samples.shape[1]
        whole=cov.mean(0)
        metric=whole+.003*np.trace(whole)/d*np.eye(d)
        for k in range(y.shape[1]):
            _,v=eigh(cov[labels==k].mean(0),metric)
            dirs.append(v[:,[-1,-2,0]])
    w=np.column_stack(dirs)/scale[:,None]
    # Sign ambiguity of generalized eigenvectors is removed deterministically.
    w *= np.sign(w[np.abs(w).argmax(0),np.arange(w.shape[1])])
    return w


def pursuit(s,y,width,pen=.01):
    """Greedily reduce ridge objective with exact three-column Schur gains."""
    n,t,k=s.shape
    z=readout(s,'stats')[:,:-1].reshape(n,3,k).transpose(0,2,1).reshape(n,-1)
    z=(z-z.mean(0))/np.maximum(z.std(0),1.e-7)
    mat=z.T@z/n+pen*np.eye(z.shape[1])
    vec=z.T@(y-y.mean(0))/n
    selected=[]
    ids=np.arange(k*3).reshape(k,3)
    for _ in range(width):
        blocks=mat[ids[:,:,None],ids[:,None,:]]
        moments=vec[ids]
        gain=np.sum(moments*np.linalg.solve(blocks,moments),axis=(1,2))
        gain[selected]=-np.inf
        winner=int(gain.argmax())
        selected.append(winner)
        cols=ids[winner]
        update=mat[:,cols]@np.linalg.inv(blocks[winner])
        vec -= update @ vec[cols]
        mat -= update @ mat[cols]
        # Selected coordinates are excluded, keep their tiny blocks invertible.
        mat[cols,cols]=1.
    return np.array(selected)


def fit_layer(x,y,mode,amp):
    a=lag(x)
    basis=directions(x,y)
    z=x@basis
    z=(z-z.mean((0,1)))/np.maximum(z.std((0,1)),1e-6)
    target=amp*np.tanh(z)
    desired=inverse(target,mode,GAIN)
    w=ridge(a,desired,1.e-6)
    projected=flow(a@w,mode,GAIN)[0]
    selected=pursuit(projected,y,WIDTH)
    return w[:,selected].copy(),projected[:,:,selected].copy()


def head(x,y,v,vlabels):
    """Fit standardized ridge and absorb all scale/centering into the affine head."""
    mu=x[:,:-1].mean(0)
    scale=np.maximum(x[:,:-1].std(0),1.e-7)
    z=np.c_[(x[:,:-1]-mu)/scale,np.ones(len(x))]
    bank=[]
    for pen in PENS:
        w=ridge(z,y,pen)
        w[:-1]/=scale[:,None]
        w[-1]-=mu@w[:-1]
        bank.append((risk(v@w,vlabels),pen,w))
    return min(bank,key=lambda r:r[0])[1:]


def metric(z,y):
    return dict(mse=risk(z,y),acc=float(np.mean(z.argmax(1)==y.argmax(1))))


def fit(x,y,n,mode,amp):
    start=time.perf_counter()
    train,val=x[:n],x[n:]
    weights=[]
    if mode not in ('ordinary','linear','quadratic'):
        for i in range(2):
            w,train=fit_layer(train,y[:n],mode,amp)
            val=flow(lag(val)@w,mode,GAIN)[0]
            weights.append(w)
    train,val=[features(v,mode)for v in (train,val)]
    if mode=='ordinary':
        cand = [(L,ridge(train,y[:n],L)) for L in (.00003,.0003,.003,.03)]
        pen,w=min(cand,key=lambda pair:risk(val@pair[1],y[n:]))
    else:
        pen,w=head(train,y[:n],val,y[n:])
    weights.append(w)
    dev=metric(val@w,y[n:])
    rec=dict(mode=mode,amplitude=amp,pen=pen,val_acc=dev['acc'],val_mse=dev['mse'],
             fit_s=time.perf_counter()-start,parameters=sum(w.size for w in weights))
    return rec,weights


def features(x,mode):
    if mode!='quadratic':
        return readout(x,'stats')
    # Independent causal moment baseline on the same input. The clock is known
    # at each prefix and the first increment is omitted.
    i,j=np.triu_indices(x.shape[-1])
    def mom(z):
        c=z.swapaxes(1,2)@z / z.shape[1]
        return c[:,i,j]
    return np.c_[x.mean(1),mom(x),mom(np.diff(x,axis=1)),np.ones(len(x))]


def predict(x,mode,w):
    if mode in ('ordinary','linear','quadratic'):
        return features(x,mode)@w[-1]
    return forward(x,w,mode,GAIN,'stats')[0]


def save(path,rows):
    with path.open('w',newline='') as fh:
        writer=csv.DictWriter(fh,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


DYNAMIC = ('hx','poly','leak')
ORDINARY = ('ordinary','linear','quadratic')
AMPS = (.035,.07,.10,.16,.26,.36,.50,.73)


def lock(x,y,n):
    records,weights={},{}
    # Every mode uses the same validation criterion and every dynamic mode
    # receives all amplitudes tried during HAR development.
    rng=np.random.default_rng(184)
    plan=[(mode,amp)for mode in DYNAMIC for amp in AMPS]+[(m,0.)for m in ORDINARY]
    for j in rng.permutation(len(plan)):
        mode,amp=plan[j]
        row,w=fit(x,y,n,mode,amp)
        records[mode,amp]=row
        weights[mode,amp]=w
        print(mode,amp,round(row['val_mse'],5),round(row['fit_s'],3),flush=True)
    chosen={}
    for mode in DYNAMIC+ORDINARY:
        items=[key for key in plan if key[0]==mode]
        best=min(items,key=lambda key:records[key]['val_mse'])
        row=dict(**records[best],grid_s=sum(records[k]['fit_s'] for k in items))
        row['weight_sha256']=hashlib.sha256(b''.join(a.astype('<f8').tobytes() for a in weights[best])).hexdigest()
        chosen[mode]=(row,weights[best])
    return [records[k] for k in plan],chosen


def paired(by_person):
    n=len(by_person['hx'])
    rng=np.random.default_rng(20186)
    ix=rng.integers(n,size=(20000,n))
    out=[]
    for ref in by_person:
        if ref=='hx':
            continue
        d=(by_person['hx']-by_person[ref])*100
        low,high=np.quantile(d[ix].mean(1),[.025,.975])
        out.append(dict(reference=ref,equal_person_delta_pp=d.mean(),actor_lo=low,
                        actor_hi=high,wins=(d>0).sum(),ties=(d==0).sum(),losses=(d<0).sum()))
    return out


def assess(x,y,who,models):
    rows,people,by_person=[],[],{}
    for mode,(rec,w) in models.items():
        z=predict(x,mode,w)
        estimate=metric(z,y)
        hits=(z.argmax(1)==y.argmax(1))
        per=[]
        for who_i in np.unique(who):
            ids=who==who_i
            per.append(hits[ids].mean())
            people.append(dict(mode=mode,person=who_i,n=ids.sum(),correct=hits[ids].sum()))
        by_person[mode]=np.array(per)
        rows.append(dict(mode=mode,amplitude=rec['amplitude'],pen=rec['pen'],parameters=rec['parameters'],
                         val_mse=rec['val_mse'],val_acc=rec['val_acc'],test_mse=estimate['mse'],
                         test_acc=estimate['acc'],test_correct=hits.sum(),person_acc=np.mean(per),
                         fit_s=rec['fit_s'],grid_s=rec['grid_s']))
    return rows,people,paired(by_person)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('task',choices=['har','av'])
    parser.add_argument('--output',type=Path,default=HERE)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    x,y,who,n,t=load(args.root,args.task,13)
    def store(key,rows):
        save(args.output/(args.task+'_'+key+'.csv'),rows)
    grid,selected=lock(x[:t],y[:t],n)
    store('grid',grid)
    store('lock',[r for r,w in selected.values()])
    # The test set is only scored after the development result is written.
    result,persons,diff=assess(x[t:],y[t:],who[t:],selected)
    store('results',result)
    store('persons',persons)
    store('paired',diff)
    for r in result:
        print(r)


if __name__=='__main__':
    main()
