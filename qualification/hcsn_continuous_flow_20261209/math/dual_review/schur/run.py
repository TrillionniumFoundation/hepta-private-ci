"""Edit the exact prior regularizer through a shift of cached fit-only total moments."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import numpy as np,json,sys,time,tempfile
from threadpoolctl import threadpool_info
from scipy.spatial.distance import cdist,pdist
from ..edit.run import units,stamp,update
from ..relay.run import Relay,alpha,x0
from hidden_solve.run import digest,normal,make_targets,GAIN
from hidden_solve.radial.run import grouped
from hidden_solve.audio.run import data,sha
from hidden_solve.deep.run import append,mx
from hidden_solve.deploy import Lean
from hidden_solve.table import approximate,library
from scipy.special import expit
here=Path(__file__).resolve().parent
base=here.parent.parent

def build(X,y,kind):
    n,d=X.shape
    centroids=grouped(X,y)
    count=np.bincount(y,minlength=10)
    U=(centroids-X.mean(0)).T
    residual=X-centroids[y]
    W=residual.T@residual/n
    lam=1. if kind=='fixed' else np.trace(W)/d
    S=W+lam*np.eye(d)
    A=np.linalg.solve(S,U)
    return dict(X=X,y=y.copy(),mu=centroids,count=count,S=S,A=A,V=None,F=X@A,lambda_reg=float(lam))

def initial(X,y,kind):
    if kind=='fixed':
        z=build(X,y,kind)
        z['V']=np.linalg.inv(z['S'])
        return z
    l,Q=np.linalg.eigh(X.T@X/len(X))
    return dict(X=X,y=y.copy(),count=np.bincount(y,minlength=10),
        sums=np.eye(10)[y].T@X,spectrum=l,rotation=Q,mean=X.mean(0))

def variable(state,corrections):
    counts=state['count'].copy()
    z=state['sums'].copy()
    X=state['X']
    y=state['y'].copy()
    l=state['spectrum']
    Q=state['rotation']
    for i,new in corrections:
        old=y[i]
        z[new]+=X[i]
        z[old]-=X[i]
        counts[old]-=1
        counts[new]+=1
        y[i]=new
    assert counts.min()>0
    means=z/counts[:,None]
    M=means.T
    U=(means-state['mean']).T
    B=M*np.sqrt(counts/len(X))
    lam=(l.sum()-np.sum(B*B))/len(l)
    assert lam>0
    helper=Q@((Q.T@np.c_[U,B])/(l[:,None]+lam))
    T,H=np.hsplit(helper,2)
    little=np.eye(len(counts))-B.T@H
    A=T+H@np.linalg.solve(little,B.T@T)
    return dict(state,count=counts,sums=z,y=y,mu=means,A=A,F=X@A,lambda_reg=float(lam),small=little)

def elapsed(a,b):
    return [(b[i]-a[i])/1.e6 for i in range(2)]

def fit(X,Q,y,kind,cache,corrections,engine,codes,apply,V):
    t0=stamp()
    if cache is None:state=build(X,y,kind)
    elif kind=='fixed':state=update(cache,*corrections[0])
    else:state=variable(cache,corrections)
    t1=stamp()
    f=units(state['F'])
    q=units(Q@state['A'])
    C=units(grouped(f,state['y']))
    width=.5/np.median(pdist(f,'cosine'))
    obs=x0+width*cdist(np.vstack((f,q)),C,'cosine')/alpha
    b,err,_=engine.emit(obs,'pair')
    normalized=(b-b[:480].mean(0))/b[:480].std(0)
    H=append(normalized)
    W,kkt=normal(H[:480],make_targets(state['y'],codes))
    score=H[480:]@W
    winner=apply(score,V).argmax(1)
    t2=stamp()
    return state,score,winner,dict(directions=elapsed(t0,t1),all=elapsed(t0,t2))

def run(path,tmp):
    pin=here/'SOURCE_MANIFEST.json'
    p=json.loads(pin.read_bytes())
    assert os.sched_getaffinity(0)=={0} and all(v['num_threads']==1 for v in threadpool_info())
    for k,h in p['files'].items():assert digest(base/k)==h,k
    raw,y,g=data(path,p)
    corrected=y[:480]
    chosen=[int(np.flatnonzero((g==j)&(y==k))[0]) for j in range(4) for k in range(10)]
    wrong=corrected.copy()
    wrong[chosen]=(wrong[chosen]+1)%10
    c=Lean()
    ap=library(tmp)
    _,V,_=approximate(c)
    codes=np.array([c.physical_logit(expit(i),GAIN) for i in (-1.,1.)])
    args=(Relay(c),codes,ap,V)
    t=stamp()
    train=raw[:480].reshape(480,-1)
    mu,sd=train.mean(0),train.std(0)
    X=(train-mu)/sd
    Q=(raw[480:].reshape(480,-1)-mu)/sd
    prep=elapsed(t,stamp())
    kinds=('fixed','variable')
    for _ in range(2):
        for kind in kinds:
            j=chosen[0]
            edits=[(j,int(corrected[j]))]
            starter=initial(X,wrong,kind)
            fit(X,Q,wrong,kind,None,edits,*args)
            fit(X,Q,wrong,kind,starter,edits,*args)
    cache={}
    extra={}
    for k in kinds:
        t=stamp()
        cache[k]=initial(X,wrong,k)
        extra[k]=elapsed(t,stamp())
    original=cache['variable']
    prior=json.loads((here.parent/'edit/RESULT.json').read_bytes())
    out=dict(manifest=digest(pin),common_setup=prep,cache_build=extra,edits=[],summary={})
    labels=wrong.copy()
    rng=np.random.default_rng(20261210)
    for step,j in enumerate(chosen):
        labels[j]=corrected[j]
        edits=[(j,int(corrected[j]))]
        jobs=[('full',k) for k in kinds]+[('edit',k) for k in kinds]
        rawout={}
        for ix in rng.permutation(4):
            name,kind=jobs[ix]
            rawout[name+'_'+kind]=fit(X,Q,labels,kind,cache[kind] if name=='edit' else None,edits,*args)
        row=dict(step=step+1,order=list(rawout))
        for kind in kinds:
            ref,s,w,time0=rawout['full_'+kind]
            local,v,pred,time1=rawout['edit_'+kind]
            cache[kind]=local
            error=mx(v-s)
            assert error<1e-8 and np.all(pred==w)
            assert np.array_equal(local['y'],labels)
            details=dict(direction_error=mx(local['A']-ref['A']),score_error=error,lambda_error=abs(local['lambda_reg']-ref['lambda_reg']),
               count=int((pred==y[480:]).sum()),winners=sha(pred.astype('u1').tobytes()),full=time0,edit=time1)
            if kind=='fixed':assert details['winners']==prior['pairs'][step]['winner_hash']
            else:
                details['min_small_eig']=float(np.linalg.eigvalsh(local['small']).min())
                assert details['min_small_eig']>0
            row[kind]=details
        out['edits'].append(row)
    assert row['variable']['count']==prior['original_regularizer_final']
    batch,score,p,time=fit(X,Q,corrected,'variable',original,[(j,int(corrected[j])) for j in chosen],*args)
    assert sha(p.astype('u1').tobytes())==row['variable']['winners']
    out['one_batch']=dict(time=time,score_error=mx(score-rawout['full_variable'][1]),
             projection_error=mx(batch['A']-rawout['full_variable'][0]['A']))
    for kind in kinds:
        for stage in ('directions','all'):
            for i,clock in enumerate(('wall','cpu')):
                f,e=[np.array([row[kind][name][stage][i] for row in out['edits']]) for name in ('full','edit')]
                out['summary'][kind+'_'+stage+'_'+clock]=dict(full=float(np.median(f)),edit=float(np.median(e)),
                    median_speed=float(np.median(f/e)),p25=float(np.quantile(f/e,.25)),p75=float(np.quantile(f/e,.75)),
                    edit_faster=int((e<f).sum()),total_full=float(f.sum()),total_edit_plus_cache=float(e.sum()+extra[kind][i]))
    return out
if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as tmp:r=run(Path(sys.argv[1]),Path(tmp))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

