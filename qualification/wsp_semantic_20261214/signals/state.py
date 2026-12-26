"""Causal quote-path features with explicit reflection parity. No outcome inputs."""
import numpy as np
from math import erf

def state(raw, anchor, slot, reflected=False):
    raw=np.asarray(raw,dtype=np.float64)
    anchor=np.asarray(anchor,dtype=np.int64)
    assert raw.ndim==3 and raw.shape[1:]==(24,3) and anchor.shape==(len(raw),)
    t=raw[:,:,0]
    # Contract quotes contain offsets relative to the last observed quote.
    # Reject a silent switch to epoch timestamps rather than guessing units.
    assert np.all(np.diff(t,axis=1)>=0) and np.all(t[:,-1]==0) and np.all(t<=0)
    assert np.all(raw[:,:,1]>0) and np.all(raw[:,:,2]>=raw[:,:,1])
    mid=(raw[:,:,1]+raw[:,:,2])/2
    r=1.e4*np.log(mid/mid[:,-1,None])
    if reflected:r=-r
    spread=1.e4*(raw[:,:,2]-raw[:,:,1])/mid
    elapsed=(t-t[:,:1])/1000
    dt=np.diff(elapsed,axis=1)
    dr=np.diff(r,axis=1)
    # Simultaneous duplicate records must represent the same midpoint.
    assert np.all((dt>0)|(abs(dr)<1.e-12))
    duration=elapsed[:,-1]
    assert np.all(duration>0)
    net=r[:,-1]-r[:,0]
    intent=(anchor//900000)*900000+450000
    assert np.all((intent-anchor>=0)&(intent-anchor<=30000))
    age=(intent-anchor)/1000
    calendar=(anchor%(24*3600000))*(2*np.pi/(24*3600000))
    clock=np.c_[np.cos(calendar),np.sin(calendar),np.cos(2*calendar),np.sin(2*calendar),
                np.cos(slot*np.pi/2),np.sin(slot*np.pi/2)]
    liquidity=np.c_[spread[:,-1],spread.mean(1),spread.std(1),np.log1p(age),
                    np.log1p(duration),np.log1p(dt.max(1))]
    variation=np.abs(dr).sum(1)
    rv=np.square(dr).sum(1)
    scale=np.maximum(np.sqrt(rv),.01)
    path_even=np.c_[np.log1p(rv),np.ptp(r,axis=1),abs(net),
                   np.sum(dr*dr,axis=1)/(variation*variation+.0001),
                   np.mean(dr[:,:-1]*dr[:,1:],axis=1),np.mean(abs(dr)<1.e-12,axis=1)]
    centered=elapsed-elapsed.mean(1,keepdims=True)
    slope=np.sum(centered*r,axis=1)/(np.square(centered).sum(1)+1.e-6)
    path_odd=np.c_[net,-r[:,-3],-r[:,-5],-r[:,-9],-r[:,-13],
                  -r.mean(1),-r.max(1)-r.min(1),np.sign(dr).mean(1),slope*300,
                  net/scale,(-r[:,-5])/scale,(-r[:,-13])/scale]
    # First passage and reset features concern the *past* 24 observations only.
    first=[];reset_o=[];reset_e=[]
    rel=r-r[:,:1]
    for barrier in (.25,.5,1.,2.):
        up=rel>=barrier;down=rel<=-barrier
        ui=np.where(up.any(1),up.argmax(1),24)
        di=np.where(down.any(1),down.argmax(1),24)
        side=np.where(ui<di,1.,np.where(di<ui,-1.,0.))
        crossing=np.minimum(ui,di)
        when=elapsed[np.arange(len(r)),np.minimum(crossing,23)]
        speed=np.where(crossing<24,1-when/duration,0.)
        first.extend([side,side*speed])
        # Reset barriers are centered anew after each historical crossing.
        last=r[:,0].copy();last_t=np.zeros(len(r));last_side=np.zeros(len(r))
        count=np.zeros(len(r));reversals=np.zeros(len(r))
        for j in range(1,24):
            inc=r[:,j]-last
            hit=np.abs(inc)>=barrier
            sign=np.sign(inc)
            reversals+=hit&(last_side!=0)&(sign!=last_side)
            count+=hit
            last=np.where(hit,r[:,j],last)
            last_t=np.where(hit,elapsed[:,j],last_t)
            last_side=np.where(hit,sign,last_side)
        reset_e.extend([np.log1p(count),np.log1p(reversals),(duration-last_t)/duration])
        reset_o.extend([last_side,(r[:,-1]-last)/barrier])
    # Gaussian diffusion posterior, conditional on a plug-in variance estimate.
    # The prior is centered and has precision equivalent to tau past seconds.
    mu=net/duration
    residual=dr-mu[:,None]*dt
    variance=(np.divide(residual*residual,dt,out=np.zeros_like(dt),where=dt>0).sum(1)
              /np.maximum(1,(dt>0).sum(1)-1))
    variance=variance.clip(1.e-8)
    beliefs=[]
    normal=np.vectorize(erf,otypes=[float])
    for tau in (60.,600.):
        mean=300*net/(duration+tau)
        deviation=np.sqrt(variance*(300+90000/(duration+tau)))
        z=mean/deviation
        beliefs.extend([mean,z,normal(z/np.sqrt(2))])
    return {
        "clock":("even",clock),"liquidity":("even",liquidity),
        "path_even":("even",path_even),"path_odd":("odd",path_odd),
        "first":("odd",np.column_stack(first)),
        "reset_even":("even",np.column_stack(reset_e)),
        "reset_odd":("odd",np.column_stack(reset_o)),
        "belief_even":("even",np.log1p(variance*300)[:,None]),
        "belief_odd":("odd",np.column_stack(beliefs))}

def select(groups, family):
    """Return even and odd arrays. Each returned row remains a single causal input."""
    names=list(groups)
    if family=='constant':names=[]
    if family=='clock_liquidity':names=['clock','liquidity']
    if family=='no_first':names=[x for x in names if not x.startswith('first')]
    if family=='no_reset':names=[x for x in names if not x.startswith('reset')]
    if family=='no_belief':names=[x for x in names if not x.startswith('belief')]
    n=len(next(iter(groups.values()))[1])
    def take(parity):
        a=[groups[k][1]for k in names if groups[k][0]==parity]
        return np.column_stack(a)if a else np.zeros((n,0))
    E,O=take('even'),take('odd')
    if O.shape[1]:
        # Three low-order interactions preserve the declared reflection parity.
        e=np.column_stack([groups['clock'][1][:,:2],np.tanh(groups['path_even'][1][:,0])])
        O=np.column_stack([O,*[O*e[:,j,None]for j in range(e.shape[1])]])
    assert np.isfinite(E).all() and np.isfinite(O).all()
    return E,O
