"""Analytic inversion with two layer-local observed reset-hit ports, no chain gradients."""
import argparse,json,sys
from pathlib import Path
from hashlib import sha256
from time import perf_counter
import numpy as np
from scipy.special import ndtr
from threadpoolctl import threadpool_limits
MU=.08-.02-.23**2/2
SIG=.23;DT=.12;W=SIG*np.sqrt(DT);A=.18
G=np.array([[.31,.09,.21],[.16,.22,.07]])
BASE=np.array([[.20,.14,.14],[.20,.14,.14]])

def hit_function(p,x,mu):
    good=x>0;x=np.maximum(x,0);m=mu[:,None]
    im=np.exp(-2*m*x/SIG**2)*ndtr((-x+m*DT)/W)
    f=np.where(good,ndtr((-x-m*DT)/W)+im,1.)
    slope=(-2*x/SIG**2)*im*good
    return (p*f).sum(axis=1),(p*slope).sum(axis=1)

def invert(p,x,target):
    l=np.full(len(p),-.8);r=np.full(len(p),.8)
    maxval,_=hit_function(p,x,l);minval,_=hit_function(p,x,r)
    feasible=(target>=minval-1e-13)&(target<=maxval+1e-13)
    v=np.clip(target,minval,maxval)
    for _ in range(48):
        mid=(r+l)/2;h,_=hit_function(p,x,mid);lo=h>v
        l=np.where(lo,mid,l);r=np.where(lo,r,mid)
    mid=(r+l)/2;h,slope=hit_function(p,x,mid)
    return mid,slope,feasible

def roll(d,w,b,targets=None,g=None,force=False):
    from stack import GRID,initial,cell
    n=len(d);states=[initial((n,)),initial((n,))]
    obs=[];des=[[],[]];inferred=[[],[]];weights=[[],[]];feasible=[[],[]];mus=[];full=[]
    for t in range(20):
        inp=d[:,t];wall=w[:,t];events=[];drifts=[];ports=[]
        for j in (0,1):
            live,r,old=states[j]
            e=(live@b[0])*np.exp(old);q=(live@b[1])*np.exp(old)
            z=np.stack([inp,b[0][3]-e,b[1][3]-q],axis=1)
            if targets is not None:
                mu,s,f=invert(live,GRID-(wall-old)[:,None],targets[:,t,j])
                des[j].append(z);inferred[j].append(mu-MU);weights[j].append(-s);feasible[j].append(f)
            if not force:mu=MU+z@g[j]
            states[j],h,ck=cell(states[j],(mu-MU)/.2,wall,b[0],b[1],"no_feedback")
            events.append(h[:,0]);drifts.append(mu);ports.append(h)
            if j==0:
                inp=np.tanh(2*(h[:,0]-.10)+(h[:,1]-.45)+h[:,3]-h[:,4])
                wall=A*np.tanh(.75*(2*h[:,2]-1)+(h[:,0]-.10))
        obs.append(np.stack(events,axis=1));mus.append(np.stack(drifts,axis=1));full.append(np.stack(ports,axis=1))
    events=np.stack(obs,axis=1);physical=np.stack(mus,axis=1);full=np.stack(full,axis=1)
    if targets is None:return events,physical,full
    result=[];new=[]
    for j in (0,1):
        z=np.concatenate(des[j]);u=np.concatenate(inferred[j]);s=np.concatenate(weights[j]);flags=np.concatenate(feasible[j])
        # Nearby drifts from steep observations are better identified. Keep
        # clipped noisy observations as weak surrogate equalities, not exact constraints.
        a=z*s[:,None];rhs=u*s
        estimate,_,rank,sval=np.linalg.lstsq(a,rhs,rcond=None)
        result.append(dict(rank=int(rank),singular_values=sval.tolist(),slope_percentiles=np.quantile(s,[0,.05,.5,.95,1]).tolist(),
           clipped_measurements=int((~flags).sum()),move_count=len(s),weighted_residual_rms=float(np.sqrt(np.mean((a@estimate-rhs)**2)))))
        new.append(estimate)
    return np.stack(new),result

def run():
    p=argparse.ArgumentParser()
    for k in ['data','stack','dual','pricing','put']:p.add_argument(k,type=Path)
    p.add_argument('--out',default=Path('results'),type=Path);a=p.parse_args()
    for dr in [a.stack,a.dual]:sys.path.insert(0,str(dr.resolve()))
    from run import read_ts
    from stack import basis
    from dual import Equity,load
    
    b=basis(Equity(load(a.pricing),load(a.put).common_wall_put),"price_two")
    names=['ArrowHead','BasicMotions','GesturePebbleZ2','GunPoint','ItalyPowerDemand','JapaneseVowels','PickupGestureWiimoteZ','RacketSports']
    drives=[[],[]];walls=[[],[]];hashes={};source_ids=[]
    for name in names:
        paths=[a.data/(name+'_'+k+'.ts') for k in ['TRAIN','TEST']]
        for f in paths:hashes[f.name]=sha256(f.read_bytes()).hexdigest()
        train,held=[read_ts(f)[0] for f in paths];mu=train.mean(axis=(0,1));sd=np.maximum(train.std(axis=(0,1)),1e-8)
        for j,x in enumerate([train,held]):
            data=np.tanh((x[:12]-mu)/sd);d=data[:,:,0]
            w=A*data[:,:,1] if data.shape[2]>1 else A*np.c_[np.zeros(len(d)),d[:,:-1]]
            drives[j].append(d);walls[j].append(w)
    d,t=[np.concatenate(q) for q in drives];w,v=[np.concatenate(q) for q in walls]
    truth,oracle_mu,train_ports=roll(d,w,b,g=G);y_test,_,port_test=roll(t,v,b,g=G)
    prior,_,_=roll(t,v,b,g=BASE)
    rng=np.random.default_rng(48416)
    obs={'float':truth,'eight_bit':np.rint(255*truth)/255,
         'four_bit':np.rint(15*truth)/15,'binomial2048':rng.binomial(2048,np.clip(truth,0,1))/2048}
    results={};arrays={'teacher':G,'initial':BASE,'source_drive':d,'source_wall':w,'held_drive':t,'held_wall':v,'train_teacher_hits':truth,
         'held_teacher_hits':y_test,'held_reference_ports':port_test,'prior_held_hits':prior}
    for k,z in obs.items():
        tic=perf_counter();g,stats=roll(d,w,b,targets=z,force=True);tim=perf_counter()-tic
        rows=[];arrays[k+'_source_observed']=z
        for i in range(5):
            if i>0:
                tic=perf_counter();g,stats=roll(d,w,b,g=g,targets=z,force=False);tim+=perf_counter()-tic
            out,_,ports=roll(t,v,b,g=g)
            if i in [0,1,4]:
                rows.append(dict(refinements=i,gains=g.tolist(),max_gain_error=float(np.max(abs(g-G))),
                        held_hit_rmse=float(np.sqrt(np.mean((out-y_test)**2))),
                        held_full_port_rmse=float(np.sqrt(np.mean((ports-port_test)**2))),
                        held_cumulative_count_max_error=float(abs((out-y_test).sum(axis=1)).max()),
                        held_peak_hit_error=float(np.max(abs(out-y_test))),fit_seconds=tim,conditioning=stats))
                arrays[k+'_g'+str(i)]=g;arrays[k+'_held'+str(i)]=out
        results[k]=rows
    summary=dict(source_waveforms=len(d),held_waveforms=len(t),datasets=names,source_hashes=hashes,
         fitted_hit_scalars=int(truth.size),teacher_drift_range=[float(oracle_mu.min()),float(oracle_mu.max())],
         baseline_held_hit_rmse=float(np.sqrt(np.mean((prior-y_test)**2))),experiments=results)
    a.out.mkdir(exist_ok=True,parents=True);npz=a.out/'replication.npz';np.savez_compressed(npz,**arrays)
    summary['arrays_sha256']=sha256(npz.read_bytes()).hexdigest()
    (a.out/'identification.json').write_text(json.dumps(summary,indent=2)+"\n")
    print({k:[(a['refinements'],a['max_gain_error'],a['held_hit_rmse']) for a in v] for k,v in results.items()})
if __name__=="__main__":
    with threadpool_limits(limits=1):run()
