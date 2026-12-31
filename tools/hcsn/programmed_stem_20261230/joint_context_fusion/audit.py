"""Independent reconstruction of suffix matches, all likelihood updates and prefix bounds."""
from math import exp,log
BINS=(32,24,16,12,8,5,3)
ALPHA=[0.,1/16,1/4,1/2,3/4,15/16,255/256]
def step(w,values):
    scaled=[u*v for u,v in zip(w,values,strict=True)]
    z=sum(scaled)
    for i,mass in enumerate(scaled):
        w[i]=(511*mass/z+1/len(w))/512
    return z

def causal(seq,raw,cost):
    global_w=[.1]*10
    local=[[1/11]*11 for _ in range(32)]
    trials=[[0,0]for _ in range(72)]
    tracked=[[1/7]*7 for _ in range(72)]
    last=[{} for _ in BINS]
    worst=[0.]*6
    source_counts=[0]*10
    for t,(row,loss)in enumerate(zip(raw,cost,strict=True)):
        probs=[exp(-x)for x in loss[:10]]
        p=probs[0]
        f,l,d,a=(int(row[i*5+4])for i in (2,3,7,9))
        bucket=int(f>=0)+2*(l>=0)+4*(d>=0)+8*(a>=0)+16*(a>=0 and d>=0 and a!=d)
        assert bucket==row[76]
        g=max(f,l)
        source=None if g<0 else 0 if f>=0 else 1
        pairs=0
        for j,(k,hist)in enumerate(zip(BINS,last,strict=True)):
            pairs+=len(hist)
            if t<k:continue
            key=seq[t-k:t]
            if g<0 and key in hist:
                g=seq[hist[key]]
                source=2+j
            m=t-4096
            if m>=k:
                gone=seq[m-k:m]
                if hist[gone]==m:del hist[gone]
            hist[key]=t
        assert g==row[77] and pairs==row[79]
        anchor=probs[1 if f>=0 or l>=0 else 9]
        check=[sum(probs)/10,anchor,step(global_w,probs),step(local[bucket],probs+[anchor]),p,p]
        if source is not None:
            source_counts[source]+=1
            pg=float(row[96])
            assert 0.<pg<=row[97]
            ix=8*source+4*(g==int(row[2]))+(pg>=.01)+(pg>=.125)+(pg>=.5)
            assert ix==row[78]
            hits,n=trials[ix]
            r=(hits+1)/(n+2)
            good=g==seq[t]
            if good:assert abs(pg-p)<1.e-11
            if r>pg:check[4]=r if good else p*(1-r)/(1-pg)
            trials[ix]=[hits+good,n+1]
            check[5]=step(tracked[ix],[(1-v)*p+v*good for v in ALPHA])
        else:
            assert row[78]==row[96]==-1
            source_counts[-1]+=1
        for i,mass in enumerate(check):
            worst[i]=max(worst[i],abs(float(loss[10+i])+log(mass)))
    assert max(worst)<1.e-9,worst
    return dict(nll_residual=worst,candidates=source_counts,occupied_groups=sum(n>0 for s,n in trials))

def bound(np,nll,prior):
    # Columns 0..15 include all adaptive causal learners, the last one is fusion.
    cumulative=np.cumsum(nll,axis=0)
    best=cumulative[:,:16].min(axis=1)
    actual=cumulative[:,16]
    v=np.exp(best[:,None]-cumulative[:,:16])
    total=v.sum(axis=1)
    expected=best+np.log(16./total)
    gap=actual-best
    residual=float(np.abs(expected-actual).max())
    assert residual<.00001 and gap.min()>-.00001 and gap.max()<log(16)+.00001
    posterior=v/total[:,None]
    assert (prior[0]==1./16).all()
    err=float(abs(prior[1:]-posterior[:-1]).max())
    assert err<1.e-10
    check=-np.log((np.exp(-nll[:,:16])*prior).sum(axis=1))
    err2=float(abs(nll[:,-1]-check).max())
    assert err2<1.e-10
    return dict(n=len(nll),maximum=float(gap.max()),minimum=float(gap.min()),last=float(gap[-1]),
                identity_max_error=residual,posterior_max_error=err,predictive_max_error=err2,
                leader=int(np.argmin(cumulative[-1,:16])),ending=posterior[-1].tolist(),
                leading_steps=np.bincount(prior.argmax(axis=1),minlength=16).tolist(),
                mean_prior=prior.mean(axis=0).tolist())
