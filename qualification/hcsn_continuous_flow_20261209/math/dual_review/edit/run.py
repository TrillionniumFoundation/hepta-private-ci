"""Exact two-column supervised metric edits, including all downstream boundary effects."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import json,sys,tempfile,time
import numpy as np
from scipy.spatial.distance import pdist,cdist
from scipy.special import expit
from threadpoolctl import threadpool_info
from ..relay.run import Relay,alpha,x0
from hidden_solve.run import digest,make_targets,normal,GAIN
from hidden_solve.deep.run import append,mx
from hidden_solve.radial.run import grouped
from hidden_solve.audio.run import data,sha
from hidden_solve.deploy import Lean
from hidden_solve.table import approximate,library

here=Path(__file__).resolve().parent
base=here.parent.parent
def stamp():return (time.perf_counter_ns(),time.process_time_ns())
def durations(stamps):
    return {name:dict(wall=(t[0]-stamps[0][0])/1e6,cpu=(t[1]-stamps[0][1])/1e6)
         for name,t in zip(('directions','prototypes','hidden','head','validation'),stamps[1:])}

def initialize(raw,labels,cache=False,old=False):
    Z=(raw-raw[:480].mean(0))/raw[:480].std(0)
    X=Z[:480]
    mu=grouped(X,labels)
    count=np.bincount(labels,minlength=10)
    center=mu-X.mean(0)
    residual=X-mu[labels]
    W=residual.T@residual/len(X)
    lam=float(np.trace(W)/X.shape[1]) if old else 1.
    S=W+lam*np.eye(X.shape[1])
    A=np.linalg.solve(S,center.T)
    V=np.linalg.solve(S,np.eye(len(S))) if cache else None
    return dict(X=Z,mu=mu,count=count,S=S,A=A,V=V,F=Z@A,y=labels.copy(),lambda_reg=lam)

def update(state,index,new):
    X,mu,p,S,A,V,F,y=(state[k] for k in ('X','mu','count','S','A','V','F','y'))
    old=y[index]
    assert old!=new and p[old]>1 and new<len(p)
    D=(X[index]-mu[[old,new]]).T
    E=np.zeros((2,len(p)))
    E[0,old]=-1/(p[old]-1)
    E[1,new]=1/(p[new]+1)
    C=np.diag([-p[old]/(p[old]-1),p[new]/(p[new]+1)])/len(y)
    H=V@D
    U=np.eye(2)+C@(D.T@H)
    J=np.linalg.solve(U,E-C@(D.T@A))
    W=np.linalg.solve(U,C)
    Vnew=V-(H@W)@H.T
    Vnew=(Vnew+Vnew.T)/2
    Q=mu+E.T@D.T
    total=p.copy()
    total[old]-=1
    total[new]+=1
    labels=y.copy()
    labels[index]=new
    return dict(X=X,mu=Q,count=total,S=S+D@C@D.T,A=A+H@J,V=Vnew,F=F+(X@H)@J,
         y=labels,lambda_reg=1.)

def units(X):
    q=np.linalg.norm(X,axis=1,keepdims=True)
    assert np.all(q>1.e-12)
    return X/q

def evaluate(state,relay,ap,V,targets,timer):
    timer.append(stamp())
    y=state['y']
    T=make_targets(y,targets)
    z=units(state['F'])
    proto=units(grouped(z[:480],y))
    gamma=.5/np.median(pdist(z[:480],'cosine'))
    obs=x0+gamma*cdist(z,proto,'cosine')/alpha
    timer.append(stamp())
    b,e,_=relay.emit(obs,'pair')
    timer.append(stamp())
    H=relay.normalized(b)
    R=append((H-H[:480].mean(0))/H[:480].std(0))
    W,kkt=normal(R[:480],T)
    timer.append(stamp())
    score=R[480:]@W
    winner=ap(score,V).argmax(1)
    timer.append(stamp())
    return dict(scores=score,winner=winner,weight=W,design=R,gamma=gamma,centers=proto,root=e,
           boundary=b,time=durations(timer),kkt=kkt)

def timed(raw,labels,state,corr,relay,ap,V,target,cache=False,old=False):
    points=[stamp()]
    if state is None:G=initialize(raw,labels,cache,old)
    else:G=update(state,*corr)
    data=evaluate(G,relay,ap,V,target,points)
    return G,data

def rank(X):return int(np.linalg.matrix_rank(X,tol=1.e-9))

def assess(zipfile,folder):
    pin=here/'SOURCE_MANIFEST.json'
    conf=json.loads(pin.read_text())
    for p,h in conf['files'].items():assert digest(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(v['num_threads']==1 for v in threadpool_info())
    x,y,g=data(zipfile,conf)
    assert np.all(g[:480]<4) and np.all(g[480:]>=4)
    raw=x.reshape(960,96)
    ids=[int(np.flatnonzero((g==k)&(y==j))[0]) for k in range(4) for j in range(10)]
    correct=y[:480]
    labels=correct.copy()
    labels[ids]=(labels[ids]+1)%10
    assert (labels!=correct).sum()==40
    cell=Lean()
    relay=Relay(cell)
    ap=library(folder)
    _,V,_=approximate(cell)
    target=np.array([cell.physical_logit(expit(s),GAIN) for s in (-1.,1.)])
    common=(relay,ap,V,target)
    def accuracy(pred):return int((pred==y[480:]).sum())
    def winners(score):return ap(score,V).argmax(1)
    for _ in range(2):
        warm,_=timed(raw,labels,None,None,*common,cache=True)
        _=timed(raw,None,warm,(ids[0],correct[ids[0]]),*common)
    state,initial=timed(raw,labels,None,None,*common,cache=True)
    old,original=timed(raw,labels,None,None,*common,cache=True,old=True)
    out=dict(source=digest(pin),cache_setup=initial['time'],initial=accuracy(initial['winner']),
             original_regularizer_initial=accuracy(original['winner']),pairs=[])
    fixed=initial['design']
    Wf=initial['weight'].copy()
    R=480*.001*np.eye(11)+fixed[:480].T@fixed[:480]
    H=np.linalg.solve(R,fixed[:480].T)
    for i,k in enumerate(ids):
        corr=(k,int(correct[k]))
        before=labels[k]
        labels[k]=correct[k]
        jobs=['full','edit'] if i%2==0 else ['edit','full']
        for job in jobs:
            if job=='edit':edited,local=timed(raw,None,state,corr,*common)
            else:ref,full=timed(raw,labels,None,None,*common)
        # An exact rank-one readout edit with both hidden layers held fixed.
        diff=make_targets(np.array([labels[k],before]),target)
        Wf+=np.outer(H[:,k],diff[0]-diff[1])
        frozen=normal(fixed[:480],make_targets(labels,target))[0]
        refF=winners(fixed[480:]@Wf)
        assert mx(frozen-Wf)<1.e-9
        # Updating the old system as if its label-dependent regularizer were frozen.
        naive=update(old,*corr)
        old2=initialize(raw,labels,cache=True,old=True)
        errors={f:mx(edited[f]-ref[f]) for f in ('S','mu','A','F')}
        errors.update({f:mx(local[f]-full[f]) for f in ('weight','boundary','scores','centers')})
        errors['inverse']=mx(edited['S']@edited['V']-np.eye(96))
        errors['directions_stationarity']=mx(edited['S']@edited['A']-(edited['mu']-edited['X'][:480].mean(0)).T)
        changes={f:rank(edited[f]-state[f]) for f in ('A','S','F')}
        changes['normalized_hidden']=rank(units(edited['F'])-units(state['F']))
        changes['prototypes']=rank(local['centers']-units(grouped(units(state['F'])[:480],state['y'])))
        assert all(abs(v)<1.e-8 for v in errors.values()) and max(changes[f] for f in ('S','A','F'))<=2
        assert np.array_equal(local['winner'],full['winner'])
        rec=dict(step=i+1,order=jobs,full=full['time'],edit=local['time'],root=local['root'],kkt=local['kkt'],
            correct=accuracy(local['winner']),readout_only_correct=accuracy(refF),
            winner_hash=sha(local['winner'].astype('u1').tobytes()),
            readout_disagrees=int((refF!=local['winner']).sum()),error=errors,change_rank=changes,
            old_lambda_shift=old2['lambda_reg']-old['lambda_reg'],old_matrix_rank=rank(old2['S']-old['S']),
            old_ignored_lambda_error=mx(naive['A']-old2['A']))
        out['pairs'].append(rec)
        old,state=old2,edited
    assert np.array_equal(state['y'],correct)
    _,original=timed(raw,labels,None,None,*common,old=True)
    q=json.loads((here.parent/'relay/RESULT.json').read_bytes())['studies']['flat_fisher']['models']['pair_affine']
    assert q['counts'][0]==accuracy(original['winner'])
    out['original_regularizer_final']=accuracy(original['winner'])
    out['timing']={}
    for stage in out['cache_setup']:
        for clock in ('wall','cpu'):
            f,e=[np.array([r[k][stage][clock] for r in out['pairs']]) for k in ('full','edit')]
            out['timing'][stage+'_'+clock]=dict(full_median_ms=float(np.median(f)),edit_median_ms=float(np.median(e)),
                paired_median=float(np.median(f/e)),paired_q25=float(np.quantile(f/e,.25)),
                paired_q75=float(np.quantile(f/e,.75)),edit_faster=int((e<f).sum()))
    # Reverse all corrections on the same cache, including the changing grouped means.
    for index in reversed(ids):state=update(state,index,int((correct[index]+1)%10))
    backwards,_=timed(raw,state['y'],None,None,*common)
    restored=evaluate(state,*common,[stamp()])
    out['round_trip']={k:mx(state[k]-backwards[k]) for k in ('mu','S','A','F')}
    out['round_trip']['winners']=int((restored['winner']!=initial['winner']).sum())
    return out

if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    with tempfile.TemporaryDirectory(dir=here) as folder:r=assess(Path(sys.argv[1]),Path(folder))
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

