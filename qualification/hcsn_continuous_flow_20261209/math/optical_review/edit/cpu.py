"""Independent full and incremental optical image replay. No cloud access."""
from pathlib import Path
import os
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']:
    os.environ[k]='1'
import sys
import json
from hashlib import sha256
import numpy as np
import scipy
from scipy.special import ndtr,expit
from scipy.linalg import lstsq,cho_factor,cho_solve
from scipy.spatial.distance import cdist
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
sys.path.insert(0,str(ROOT/'matched_baselines'))
from interleave_audit import ScalarReference

SEEDS=(271,577,911)
ARMS=('RBF','CountExact','SmoothExact')
INPUT='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
sha=lambda buf:sha256(buf).hexdigest()
digest=lambda x:sha(np.asarray(x).tobytes())
peak=lambda x:float(abs(x).max())


def price():
    """Independent integral and spline equity, bracketed inverse threshold."""
    ref=ScalarReference()
    a=2-6*np.linspace(0.,4.,16385)
    x=.03+.1*expit(-a)
    E=ref.E(x)
    data=[]
    worst=0.
    for smooth in [False,True]:
        def residual(c):
            cost,d,rho=ref.fields(c)
            hit=np.exp(-1.5*(x-c))
            value=ref.se*(E+hit*d/1.5)
            second=1.25*hit*(1-np.expm1(-4.5*(x-c))/3.) if smooth else ref.sn*hit/rho
            return cost-ref.low-ref.span*expit(a+(value-second)/4.)
        L,R=np.full_like(a,-.016),np.full_like(a,-.004)
        assert np.all(residual(L)>0) and np.all(residual(R)<0)
        for _ in range(46):
            mid=.5*(L+R)
            positive=residual(mid)>0
            L[positive]=mid[positive]
            R[~positive]=mid[~positive]
        c=.5*(L+R)
        worst=max(worst,peak(residual(c)))
        g=x-c
        vol=.25*np.sqrt(.1)
        F=ndtr((.1/64-g)/vol)+np.exp(.5*g)*ndtr((-.1/64-g)/vol)
        data.extend([(-.010-c)/.006,F])
    assert worst<1.e-10
    return np.stack(data),dict(worst_residual=worst,equity_probe=ref.spline_error)


def centers(x,y,seed,groups,reference):
    result=[]
    for g in groups:
        rows=x[y==g]
        rng=np.random.default_rng(1000*seed+g)
        mu=rows[rng.choice(len(rows),5,replace=False)].copy()
        for _ in range(8):
            if reference:
                gap=rows[:,None]-mu
                sqdist=np.add.accumulate(gap*gap,axis=-1)[...,-1]
            else:
                sqdist=cdist(rows,mu,metric='sqeuclidean')
            idx=sqdist.argmin(1)
            for j in range(5):
                matched=rows[idx==j]
                if len(matched):
                    mu[j]=np.add.accumulate(matched,axis=0)[-1]/len(matched) if reference else matched.mean(0)
        result.append(mu)
    return np.concatenate(result)


def design(x,mu,table,reference):
    # Two implementations for squared distances, interpolation and exact moments.
    val=[]
    for i in range(8):
        s=slice(8*i,8*(i+1))
        if reference:
            v=cdist(x[:,s],mu[:,s],'sqeuclidean')
        else:
            v=np.sum((x[:,None,s]-mu[None,:,s])**2,axis=-1)
        val.append(v)
    d=np.cumsum(np.stack(val),axis=0)/(8*np.arange(1,9)[:,None,None])
    assert d.min()>=0. and d.max()<=4.
    j=4096*d
    i=np.minimum(j.astype(int),len(table[0])-2)
    fraction=j-i
    result=[np.exp(-1.5*d[-1])]
    for ty,tf in [(table[0],table[1]),(table[2],table[3])]:
        if reference:
            y=ty[i]*(1.-fraction)+ty[i+1]*fraction
            f=tf[i]*(1.-fraction)+tf[i+1]*fraction
            mass=ready=disabled=0.
            for q,t in zip(f,y):
                mass=q*(1.-mass)
                ready,disabled=(1.-q)*ready+disabled,mass*t
            result.append(ready+disabled)
        else:
            y=ty[i]+fraction*(ty[i+1]-ty[i])
            f=tf[i]+fraction*(tf[i+1]-tf[i])
            h=prev=mass=0.
            for q,t in zip(f,y):
                mass=q*(1.-mass)
                h=(1.-q)*h+q*prev+mass*t
                prev=mass*t
            result.append(h)
    return np.stack(result)


def regress(features,y,hold,full):
    z=features.mean(0)
    sd=np.sqrt(np.mean((features-z)**2,axis=0))
    assert min(sd)>0.
    x=(features-z)/sd
    targets=2*np.eye(10)[y]-1.
    b=targets.mean(0)
    if full:
        lhs=np.vstack([x,np.sqrt(.001*len(y))*np.eye(50)])
        rhs=np.vstack([targets-b,np.zeros((50,10))])
        coef,_,rank,_=lstsq(lhs,rhs,lapack_driver='gelsy')
        assert rank==50
        scores=(hold-z)/sd@coef+b
    else:
        normal=x.T@x+len(y)*.001*np.eye(50)
        coef=cho_solve(cho_factor(normal),x.T@(targets-b))
        scores=hold@(coef/sd[:,None])+(b-z@(coef/sd[:,None]))
    beta=coef/sd[:,None]
    bias=b-z@beta
    assert np.all(np.isfinite(scores))
    return beta,bias,scores


def transitions(pred,old,y,mask):
    a=old[mask]==y[mask]
    b=pred[mask]==y[mask]
    return [int(mask.sum()),int(a.sum()),int(b.sum()),int((a&~b).sum()),
            int((~a&b).sum()),int((old[mask]!=pred[mask]).sum())]


def report(pred,old,initial,y,group):
    allrows=np.ones(len(y),bool)
    out=dict(correct=int(np.sum(pred==y)),pred_sha=digest(pred))
    if group>=0:
        observed=y//2
        masks=dict(all=allrows,outside=observed!=group,arriving=observed==group,
                   previous=observed<group,future=observed>group)
        out['change']={k:transitions(pred,old,y,m) for k,m in masks.items()}
        out['vs_initial']=transitions(pred,initial,y,allrows)
        assert np.array_equal(np.array(out['change']['outside']),
                              np.add(out['change']['previous'],out['change']['future']))
    return out


def fold(X,Y,hold,seed,table,raw):
    ids=np.setdiff1d(np.arange(len(Y)),hold)
    stream=ids[0::5]
    source=np.delete(ids,np.arange(0,len(ids),5))
    batches=[source]+[stream[Y[stream]//2==g] for g in range(5)]
    assert np.array_equal(np.sort(np.concatenate(batches)),ids)
    assert all(len(np.unique(Y[b]))==2 for b in batches[1:])
    xv,yv=X[hold],Y[hold]
    key=f'{seed}_{hold[0]}'
    record=dict(start=int(hold[0]),seed=seed,n=len(hold),batches=[len(x) for x in batches],
                stream_sha=digest(np.concatenate(batches).astype('<i8')),steps=[])
    current=np.array([],dtype=int)
    baseline,prev={},{}
    for step,batch in enumerate(batches):
        current=np.concatenate([current,batch])
        x,y=X[current],Y[current]
        assert np.intersect1d(hold,current).size==0
        # Fresh independent centers and complete train/hold design at every step.
        full=centers(x,y,seed,range(10),True)
        H=design(x,full,table,True)
        Z=design(xv,full,table,True)
        if not step:
            local=centers(x,y,seed,range(10),False)
            cache=design(x,local,table,False)
            fixed=local.copy()
            frozenH=H.copy()
            frozenZ=Z.copy()
            touched=0
        else:
            before=local.copy()
            h0=len(x)-len(batch)
            k=2*(step-1)
            cols=slice(5*k,5*k+10)
            local[cols]=centers(x,y,seed,[k,k+1],False)
            cache[:,:,cols]=design(x[:h0],local[cols],table,False)
            cache=np.concatenate([cache,design(x[h0:],local,table,False)],axis=1)
            frozenH=np.concatenate([frozenH,design(x[h0:],fixed,table,True)],axis=1)
            touched=int(np.sum(np.any(local!=before,axis=1)))
            assert touched<=10
            assert np.array_equal(np.delete(local,cols,axis=0),np.delete(before,cols,axis=0))
        assert np.array_equal(full,local)
        fresh_hold=design(xv,local,table,False)
        errh=peak(H-cache)
        assert errh<1.e-10
        row=dict(n_train=len(current),centers_sha=digest(full),changed_centers=touched,
                 design_absmax=errh,models={})
        for j,arm in enumerate(ARMS):
            W,b,A=regress(H[j],y,Z[j],True)
            B,d,C=regress(cache[j],y,fresh_hold[j],False)
            q=A.argmax(1).astype('u1')
            assert np.array_equal(q,C.argmax(1))
            # Head-only rebuilding uses all observed labels with unchanged initial centers.
            _,_,frozen=regress(frozenH[j],y,frozenZ[j],True)
            head=frozen.argmax(1).astype('u1')
            if not step:
                baseline[arm]=q
                prev[arm]=prev[arm+'H']=q
                assert np.array_equal(head,q)
            rec=dict(edit=report(q,prev[arm],baseline[arm],yv,step-1),
                     head=report(head,prev[arm+'H'],baseline[arm],yv,step-1),
                     full_edit_error=[peak(W-B),peak(b-d),peak(A-C)],
                     disagreement_full_head=int(np.sum(q!=head)),
                     full_correct_head_wrong=int(np.sum((q==yv)&(head!=yv))),
                     head_correct_full_wrong=int(np.sum((head==yv)&(q!=yv))))
            assert max(rec['full_edit_error'])<1.e-8
            row['models'][arm]=rec
            raw[f'{key}_{step}_{arm}']=np.stack([q,head])
            prev[arm]=q
            prev[arm+'H']=head
        record['steps'].append(row)
    return record


def run(out):
    X,Y=load_digits(return_X_y=True)
    assert sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==INPUT
    X=X/8.-1.
    table,checks=price()
    raw={'labels':Y.astype('u1')}
    result=dict(input_sha=INPUT,arms=ARMS,affinity=sorted(os.sched_getaffinity(0)),
                numpy=np.__version__,scipy=scipy.__version__,table_reference=checks,
                table_sha=digest(table),transition_fields=['n','before','after','lost','gained','changed'],
                folds=[])
    assert result['affinity']==[2]
    assert all(t['num_threads']==1 for t in threadpool_info())
    for seed in SEEDS:
        for hold in np.array_split(np.arange(len(Y)),5):
            result['folds'].append(fold(X,Y,hold,seed,table,raw))
            print(seed,hold[0],'ok',flush=True)
    with (out/'HELD.npz').open('xb') as f:
        np.savez_compressed(f,**raw)
    result['held_sha']=sha((out/'HELD.npz').read_bytes())
    with (out/'CPU.json').open('x') as f:
        json.dump(result,f,separators=(',',':'),allow_nan=False)


if __name__=='__main__':
    run(HERE)

