"""Tighter certificates with exact dyadic inequalities, using no new scores for selection."""
from .ball import (np,dyadic,Profile,PAIRS,certify,guarantee,ball_check,
                   solve,trust,pair_fit,R,Fraction)
from .study import (settings,OUT,Path,data,prepare,SEEDS,ORDERS,save,read,argparse)
from .ball import RADII


def angles(x,old,w):
    # To compare pair margins we only need a positive multiple of w.
    a,p=dyadic(x)
    b,q=dyadic(old)
    c,_=dyadic(w)
    n2=(a*a).sum(1)
    assert all(n2<=4*(1<<(2*p)))
    scores=a@b
    wins=scores.argmax(1)
    top=scores[np.arange(len(a)),wins]
    global_safe=np.ones(len(x),bool)
    local_safe=global_safe.copy()
    limits=[]
    for i,j in PAIRS:
        u=b[:,i]-b[:,j]
        v=c[:,i]-c[:,j]
        uu=u@u
        vv=v@v
        uv=u@v
        if vv==0 or uv<=0:
            num,den=uu,1
        else:
            num,den=uu*vv-uv*uv,vv
        assert num>=0 and den>0
        limits.append(Fraction(4*num,den<<(2*q)))
        need=(wins==i)|(wins==j)
        # Integer pair margin magnitude in units 2^(-p-q).
        diff=scores[:,i]-scores[:,j]
        lhs=diff*diff*den
        global_safe&=~need|(lhs>4*num*(1<<(2*p)))
        local_safe&=~need|(lhs>num*n2)
    assert not any(global_safe&~local_safe)
    # Verification only. The new score array first enters here.
    actual=(a@c).argmax(1)
    assert not np.any((actual!=wins)&local_safe)
    np.testing.assert_array_equal(actual,(x@w).argmax(1))
    return global_safe,local_safe,wins,actual,max(limits)


def refine(root,out):
    rows=[]
    cfg=settings()
    pen,gain=cfg['joint']
    for seed in SEEDS:
        x,y,a=data(root)
        z,t,stream,views,_,_=prepare(x,y,a,seed,slice(767,None),'hx')
        query=np.hstack(views)
        for rev in ORDERS:
            m=Profile(z,t,pen,gain)
            for j,u,v in stream[::-1] if rev else stream:
                m.add(j,u,v)
            A,B,f=m.eliminate()
            baseline=m.old
            H=B-A@baseline
            choices=dict(joint=solve(A,B),rms=trust(A,B,m.s/len(z),baseline)[0],
                         frobenius=trust(A,B,4*np.eye(2*R),baseline,radius=.03*(1-1.e-10))[0])
            for eps in RADII:
                choices[f'pair_{eps:g}']=pair_fit(A,H,baseline,eps)[0]
            for name,w in choices.items():
                global_safe,local_safe,before,after,limit=angles(query,baseline,w)
                assert limit<=certify(w,baseline)
                fallback=np.where(local_safe,after,before)
                np.testing.assert_array_equal(fallback,before)
                rows.append(dict(method=name,seed=seed,reverse=int(rev),angle_max=np.sqrt(float(limit)),
                           count=len(before),ball=int(sum(global_safe)),local=int(sum(local_safe)),
                           changed=int(sum(before!=after)),fallback=int(sum(~local_safe)),
                           safe_changes=int(sum(local_safe&(before!=after)))))
    save(out/'refined.csv',rows)
    original=read(out/'protection.csv')
    for name in choices:
        group=[r for r in rows if r['method']==name]
        total=sum(r['count'] for r in group)
        simple=next(r for r in original if r['method']==name)
        changed=sum(r['changed'] for r in group)/total
        np.testing.assert_allclose(changed,float(simple['changed']))
        ball=sum(r['ball'] for r in group)/total
        local=sum(r['local'] for r in group)/total
        assert float(simple['guaranteed'])<=ball+1.e-10 and ball<=local
        print(name,total,round(float(simple['guaranteed']),6),round(ball,6),round(local,6),
              sum(r['fallback'] for r in group),sum(r['changed'] for r in group),flush=True)


def tests():
    # A positive rescaling leaves every strict winner certified.
    rng=np.random.default_rng(77)
    w=rng.normal(size=(64,4))
    x=rng.normal(size=(120,64))*.1
    a,b,_,_,e=angles(x,w,2*w)
    assert a.all() and b.all() and e==0
    # With directions reversed, no winner is safe.
    a,b,_,_,_=angles(x,w,-w)
    assert not a.any() and not b.any()
    a,b,_,_,_=angles(x,w,np.zeros_like(w))
    assert not b.any()
    assert not ball_check(np.full((2,64),.26)).any()
    for _ in range(4):
        angles(x,w,w+.1*rng.normal(size=w.shape))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--out',type=Path,default=OUT)
    args=p.parse_args()
    tests()
    refine(args.root,args.out)
