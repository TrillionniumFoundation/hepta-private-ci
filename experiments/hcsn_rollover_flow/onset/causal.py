"""Data-dependent rotations. Ridge fits every injection, checks forward-only cell implementation."""
import csv
from pathlib import Path
import sys
import numpy as np
from scipy.linalg import solve

from flow.paired import load, risk
from flow.kernel import flow
from onset.protocol import transmit, bound

ROOT=Path(__file__).resolve().parent
FREQ=(0.,.125,.5,1.,2.)
PENALTIES=(1.e-5,1.e-4,1.e-3,1.e-2,1.e-1)
TASKS=("av","har","digits")
MODES=("ordinary","leak","hx")


def standardized(x,n):
    a=x[:n]
    return (x-a.mean((0,1)))/np.maximum(a.std((0,1)),.01)


def prepare(x,n,task,mode):
    x=np.diff(x,axis=1,prepend=x[:,:1]) if task=="av" else x
    x=4.*np.tanh(standardized(x,n)/4.)
    u=x.copy()
    u[:,1:]-=.65*x[:,:-1]
    rep=u if mode=="ordinary" else flow((.24/.45)*u,mode,1.5)[0]
    q=standardized(rep,n)
    phase=np.tanh(standardized((q*q).mean(2,keepdims=True),n)[:,:,0])
    features=np.concatenate([q,standardized(q*q,n),np.ones((*q.shape[:2],1))],2)
    # Bound the sum of squared feature norms without seeing future tokens.
    features=features/np.sqrt(features.shape[1]*(1.+(features**2).sum(2,keepdims=True)))
    assert np.max(np.sum(features**2,axis=(1,2)))<=1.
    return features,phase


def design(x,phase):
    # Exclude the local rotation of each injection itself.
    future=np.cumsum(phase[:,::-1],axis=1)[:,::-1]-phase
    return (x[:,:,None,:]*np.stack([np.cos(future),-np.sin(future)],2)[:,:,:,None]).reshape(len(x),-1)


def fit(features,control,y,n,t,mode,task):
    records=[]
    best={}
    for rate in FREQ:
        a=control*rate
        z=design(features[:t],a[:t])
        train=z[:n]
        g=train.T@train/n
        b=train.T@y[:n]/n
        for lam in PENALTIES:
            w=solve(g+lam*np.eye(len(g)),b,assume_a='pos')
            err=float(np.linalg.norm(g@w+lam*w-b))
            assert err<1.e-11
            loss=risk(z[n:]@w,y[n:t])
            obj=risk(train@w,y[:n])+lam*np.sum(w*w)
            records.append(dict(task=task,mode=mode,rate=rate,lam=lam,train=obj,
                                linear_residual=err,validation=loss))
            group="locked" if rate==0 else "rotating"
            if group not in best or loss<best[group][0]:
                best[group]=(loss,rate,lam,w)
    return best,records


def forward(f,a,w,bits,scale,skip=False):
    # No suffix angle, targets, winning label, or accumulated analog state is sent separately.
    weights=w.reshape(f.shape[1],2,f.shape[2],-1)
    state=np.zeros((len(f),2,w.shape[1]))
    regimes=np.zeros(3,dtype=np.int64)
    for i in range(f.shape[1]):
        c,s=np.cos(a[:,i,None]),np.sin(a[:,i,None])
        r,q=state[:,0],state[:,1]
        state=np.stack((c*r-s*q,s*r+c*q),1)+np.einsum("id,hdc->ihc",f[:,i],weights[i])
        regimes+=[np.sum(state<=-.02),np.sum(abs(state)<.02),np.sum(state>=.02)]
        if not skip:
            state=transmit(state,scale,bits=bits)
    return state[:,0],regimes


def replay(task,mode,selected,x,control,y):
    rows=[]
    for group,(loss,rate,lam,w) in selected.items():
        z=design(x,rate*control)
        ref=z@w
        scale=.017/np.sqrt(1.+np.sum(w*w))
        f,_=forward(x,rate*control,w,0,scale,True)
        np.testing.assert_allclose(f,ref,atol=1.e-12)
        raw=ref.argmax(1)
        truth=y.argmax(1)
        sorted_ref=np.sort(ref,axis=1)
        gaps=sorted_ref[:,-1]-sorted_ref[:,-2]
        erased=design(x,control*0.)@w
        for bits in (0,16,20,24):
            out,regime=forward(x,rate*control,w,bits,scale)
            max_delta=float(np.max(abs(out-ref)))
            # The analytic quantizer bound uses exact arithmetic. Allow a measured
            # small tolerance for the separate double implementation.
            budget=bound(x.shape[1],scale,bits) if bits else 0.
            assert max_delta<=budget+2.e-9
            win=out.argmax(1)
            keep=gaps>2*(budget+2.e-9)
            assert np.all(win[keep]==raw[keep])
            rows.append(dict(task=task,mode=mode,group=group,rate=rate,lam=lam,bits=bits,
                val_loss=loss,score_loss=risk(out,y),rows=len(out),correct=int(np.sum(win==truth)),
                changed=int(np.sum(win!=raw)),separated=int(np.sum(keep)),max_delta=max_delta,
                ideal_error_bound=budget,scale=scale,weights=w.size,negative=regime[0],middle=regime[1],
                positive=regime[2],erased_correct=int(np.sum(erased.argmax(1)==truth)),
                erased_changes=int(np.sum(raw!=erased.argmax(1))),
                erased_loss=risk(erased,y)))
    return rows


def run(data):
    models=[]
    grid=[]
    for task in TASKS:
        x,y,_,n,t=load(data,task,13)
        for mode in MODES:
            f,a=prepare(x[:t],n,task,mode)
            selected,records=fit(f,a,y,n,t,mode,task)
            grid.extend(records)
            models.append((task,mode,selected))
    outputs=[]
    # All candidates chosen before the first test replay.
    for task,mode,selected in models:
        x,y,_,n,t=load(data,task,13)
        f,a=prepare(x,n,task,mode)
        ref,q=prepare(x[:t],n,task,mode)
        np.testing.assert_allclose(f[:t],ref,atol=1.e-14)
        np.testing.assert_allclose(a[:t],q,atol=1.e-14)
        outputs.extend(replay(task,mode,selected,f[t:],a[t:],y[t:]))
        print(task,mode,[(r["group"],r["rate"],r["correct"],r["erased_correct"])
                         for r in outputs[-8::4]],flush=True)
    return grid,outputs


def save(name,rows):
    with (ROOT/name).open('w') as stream:
        out=csv.DictWriter(stream,list(rows[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def check():
    grid,rows=[list(csv.DictReader((ROOT/name).read_text().splitlines())) for name in ("grid.csv","causal.csv")]
    assert len(rows)==72 and len(grid)==225
    assert all(float(r["linear_residual"])<1.e-11 for r in grid)
    for r in rows:
        group=[p for p in grid if p["task"]==r["task"] and p["mode"]==r["mode"] and
               ((float(p["rate"])>0)==(r["group"]=="rotating"))]
        assert float(r["val_loss"])==min(float(e["validation"]) for e in group)
        assert int(r["changed"])<=int(r["rows"])-int(r["separated"])
        assert float(r["max_delta"])<=float(r["ideal_error_bound"])+2.e-9
        if int(r["bits"])==0:
            assert int(r["changed"])==0
    return grid,rows


if __name__=="__main__":
    assert __debug__
    if len(sys.argv)>1:
        actual=run(sys.argv[1])
        if "--write" in sys.argv:
            save("grid.csv",actual[0])
            save("causal.csv",actual[1])
    saved=check()
    if len(sys.argv)>1:
        for before,after in zip(saved,actual,strict=True):
            for row,new in zip(before,after,strict=True):
                for key,v in new.items():
                    if isinstance(v,(float,np.floating)):
                        assert abs(float(row[key])-v)<2.e-8,key
                    else:
                        assert row[key]==str(v),(key,row[key],v)
    print("Verified onset rotation grid and replays")
