"""Behavior-safe parameter ambiguity and fatal near-tie ambiguity."""
from feasibility import check as verify_alias
from judge import *


def hidden_alias(ref,panel):
    # A different first-layer row in a weakly observed direction of the
    # true calibration design. The public policy remains unchanged.
    q=all_designs(ref)['early128']
    full=columns(ref,q)[1]
    front,info=old_front(ref,0,q,full)
    plans=probes(SEEDS[0],52)
    obs=output(ref,0,plans)
    t=joined(ref['network'])
    z=np.linalg.svd(full[:,KEEP],full_matrices=False)[2][-1]
    z*=.125/np.max(abs(z))
    t[0,KEEP]+=z
    other=replace(ref,t)
    first,second=[log_front(c,q,full,0,24)[0]for c in (ref,other)]
    assert np.array_equal(first,second)
    a,b=[measure(c,plans)for c in (ref,other)]
    assert np.array_equal(np.rint(a*2**24),np.rint(b*2**24))
    tlog=verify_alias(ref,other,info,obs,panel)
    assert tlog['scores']['twin']['plans']==0
    cert=read(AREA/'fixed.json')['e6']['shared']
    assert cert['worlds']==len(panel)
    return dict(**tlog,max_signal=float(np.max(abs(a-b))),bound=cert['low'])


def synthetic(ref):
    # At t=0 only the W+R continuation row is exposed. At t=1,...,5
    # an exact analytic null can be formed from five shifted tanh units
    # and an intercept. The numeric reconstruction is checked below.
    w=np.zeros((48,85));w[:6,0]=1.
    b=np.zeros(48);b[:5]=np.linspace(-1,1,5)
    times=np.arange(7)[:,None]/6.
    H=lift(np.tanh(times+b[None,:5]))
    v=np.linalg.svd(H[1:6],full_matrices=True)[2][-1]
    v*=np.sign(H[0]@v)*2.**-25/np.max(abs(v))
    assert np.max(abs(H[1:6]@v))<1.e-20 and H[0]@v>1.e-15
    models=[]
    for sign in (1,-1):
        read=np.zeros((4,48));read[0,5]=.2
        bias=np.array([.25,.25,-.25,.1])
        for k,a in enumerate((1,-1,-1)):
            read[k,:5]=sign*a*v[:5]
            bias[k]+=sign*a*v[5]
        models.append(reload_cfg(dict(ref,network=mapping(w,b,read,bias))))
    return models,v


def deadly(ref,panel):
    (a,b),v=synthetic(ref)
    rows=[]
    for c in (a,b):
        w,t,v2,r=arrays(c['network'])
        out=[]
        for j in range(7):
            x=np.zeros(85)
            x[0]=j/6
            z=v2@np.tanh(w@x+t)+r
            belief=2*float(actor(c).sigmoid(z[3]))-1
            q=np.r_[0.,z[:3],-belief,belief]
            out.append(q)
        rows.append(np.asarray(out))
    first,second=rows
    assert first[0,1]>first[0,2] and second[0,1]<second[0,2]
    for t in range(7):
        masks=[(0,1,2,4,5)]if t==0 else [(0,4,5)]if t==6 else [
            (0,1,4,5),(0,1,2,4,5),(0,1,3,4,5)]
        for mask in masks:
            values=np.array([a[t,list(mask)].sum()for a in rows])
            assert np.rint(values[0]*2**24)==np.rint(values[1]*2**24)
    for p in panel:
        s=CTX.initial(p)
        assert tuple(alg.legal(p,s))==(0,1)
        assert CTX.public_features(p,s)[0]==0
    old=probes(SEEDS[0],52)
    q1,q2=[measure(m,old)for m in (a,b)]
    assert np.array_equal(np.rint(q1*2**24),np.rint(q2*2**24))
    scores=evaluate(dict(healthy=a,twin=b),panel)
    assert scores['twin']['plans']==len(panel)
    signed=[float(x[0,1]-x[0,2])for x in rows]
    code=np.rint(np.asarray(signed)*2**44).astype(int)
    assert abs(code[0]-code[1])>4
    return dict(peak=float(np.max(abs(v))*2),root_gap=signed,
           difference_codes=code.tolist(),scores=scores,
           old_max=float(np.max(abs(q1-q2))),max_later=float(abs(first[1:6]-second[1:6]).max()))


def main():
    cfg=make_parent(0)[0]
    held=worlds.sample(SECOND,96,'new-real-front')
    write('limits.json',dict(safe=hidden_alias(cfg,held),critical=deadly(cfg,held)))


if __name__=='__main__':main()
