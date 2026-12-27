"""Actor-level exact sign-flip and aligned-pair sensitivity statistics."""
import numpy as np


def flip(d):
    # Two-sided conditional test under independent within-actor sign symmetry.
    d=np.asarray(d)
    def values(z):
        a=np.zeros(1)
        for j in z:
            a=np.r_[a-j,a+j]
        return a
    t=abs(d.sum())-1e-11
    if t<=0:
        return 1.
    u=values(d[:len(d)//2])
    v=np.sort(values(d[len(d)//2:]))
    n=np.searchsorted(v,-t-u,side='right')+len(v)-np.searchsorted(v,t-u,side='left')
    return float(np.sum(n)/2**len(d))


def holm(p):
    order=np.argsort(p)
    adjust=np.zeros(len(p))
    adjust[order]=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(len(p),0,-1)))
    return adjust


def comparisons(role,models,pairs):
    obs=next(iter(models.values()))
    assert len(obs)==27
    ix=np.random.default_rng(813500).integers(0,27,size=(25000,27))
    outcome=[]
    for a,b in pairs:
        for j,name in enumerate(('accuracy_pp','risk_reduction')):
            d=(models[a][:,j]-models[b][:,j])*(100 if j==0 else -1)
            lower,upper=np.quantile(np.mean(d[ix],axis=1),[.025,.975])
            outcome.append(dict(split=role,first=a,reference=b,outcome=name,
                                delta=d.mean(),lo=lower,hi=upper,wins=int(sum(d>1e-10)),
                                ties=int(sum(abs(d)<=1e-10)),losses=int(sum(d< -1e-10)),p=flip(d)))
    p=holm(np.array([r['p'] for r in outcome]))
    for j,row in enumerate(outcome):
        row["p_holm"]=p[j]
    return outcome


def shuffle(models,views,y,actor):
    # Same actor and same prompt, replacing video scores only. The line IDs
    # reset for the two new prompts, so the two cohorts are never mixed.
    rows=[]
    for (mode,kind),(inputs,w) in models.items():
        if kind not in ('orth','convex'):
            continue
        assert inputs==[(mode,'a'),(mode,'v')]
        a,v=views[mode,'a']@w[:4],views[mode,'v']@w[4:]
        assert len(a)==135*4
        assert np.all(actor.reshape(-1,4)==actor.reshape(-1,4)[:,:1])
        block=(a.reshape(-1,4,1,4)+v.reshape(-1,1,4,4))
        assert np.allclose(block[:,np.arange(4),np.arange(4)].reshape(-1,4),a+v)
        target=y.reshape(-1,4,1,4)
        losses=np.sum((block-target)**2,axis=-1)
        hits=(block.argmax(-1)==target.argmax(-1))
        # Expectation over all 24 permutations in each four-clip block.
        mask=np.eye(4,dtype=bool)
        base=losses[:,mask].mean(1)
        gain=((losses.mean((1,2))-base)).sum()/len(base)
        analytic=2*np.mean(np.sum((target[:,:,0]-a.reshape(-1,4,4))*
                     (v.reshape(-1,4,4)-v.reshape(-1,4,4).mean(1,keepdims=True)),2))
        assert abs(gain-analytic)<1e-12
        rows.append(dict(mode=mode,training=kind,aligned_acc=hits[:,mask].mean(),
                         shuffled_acc=hits.mean(),other_acc=hits[:,~mask].mean(),
                         aligned_risk=base.mean(),shuffled_risk=losses.mean(),
                         residual_covariance_twice=analytic))
    return rows
