"""Synthetic indistinguishable dense front ends and the unavoidable lag alias."""
from cases import *
from dense_solver import design,effective,project
from evaluation import evaluate


def alias(cfg,p7,p8,public):
    w,b,v,d=arrays(cfg['network'])
    a=w.copy();a[0,5]+=.125
    t=w.copy();t[0,6]+=.25
    one=reload_cfg(dict(cfg,network=mapping(a,b,v,d)))
    two=reload_cfg(dict(cfg,network=mapping(t,b,v,d)))
    gaps=[]
    for q,x,_ in (p7,p8):
        gaps.append(float(np.max(abs(emit(one,q,x,[0])-emit(two,q,x,[0])))))
    assert max(gaps)<1.e-12
    scores=evaluate(dict(healthy=one,twin=two),public)
    assert not scores['twin']['plans']
    return dict(max_hidden=max(gaps),pair=scores)


def spoof(cfg,p7,p8,panels,public):
    # A single damaged archive could have had either of two synthetic
    # references. Fix even the complete first three rows, not just their labels.
    w,b,v,d=arrays(cfg['network'])
    t=joined(cfg['network'])
    sub=np.vstack((p7[1],p8[1]))
    rng=np.random.default_rng(28013973)
    rnd=rng.standard_normal(t.shape)
    rnd[:3]=0.
    shift=rnd-(rnd@sub.T)@np.linalg.pinv(sub.T)
    shift*=.125/np.max(abs(shift))
    assert np.max(abs(shift@sub.T))<1.e-12 and np.max(abs(shift[:3]))==0.
    other=dict(cfg,network=mapping((t+shift)[:,:85],(t+shift)[:,85],v,d))
    x=inputs(cfg,panels)
    first,second=(design(model['network'],x) for model in (cfg,other))
    params=[]
    for row,H,K in zip(effective(cfg['network']),first,second,strict=True):
        matrix=np.column_stack([H,-K])
        both=np.r_[row,row]
        projected=both-np.linalg.pinv(matrix)@(matrix@both)
        assert np.max(abs(matrix@projected))<1.e-12
        params.append(projected)
    models=[]
    for source,rows in zip((cfg,other),np.split(np.stack(params),2,axis=1),strict=True):
        assert np.max(abs(rows))<4
        models.append(reload_cfg(dict(cfg,network=project(source['network'],rows))))
    first,second=models
    assert np.array_equal(joined(first['network'])[:3],joined(second['network'])[:3])
    a,b=[measure(obj,panels)for obj in models]
    assert np.array_equal(np.rint(a*2**24),np.rint(b*2**24))
    delta=[]
    for q,X,_ in (p7,p8):
        rows=[emit(model,q,X,np.arange(48))for model in models]
        gap=float(np.max(abs(rows[0]-rows[1])))
        delta.append(gap)
        assert np.array_equal(np.rint(rows[0]*2.**36),np.rint(rows[1]*2.**36))
    scores=evaluate(dict(healthy=first,twin=second),public)
    return dict(frozen_rows=3,public_rank=int(np.linalg.matrix_rank(sub)),
           hidden=max(delta),output=float(np.max(abs(a-b))),max_change=float(np.max(abs(shift))),
           labels=[sha256(canonical(c['network'])).hexdigest()for c in models],scores=scores)
