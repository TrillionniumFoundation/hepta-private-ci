"""A rigorous second preimage of the seven frozen hidden readings in real arithmetic."""
from enclosure import BITS,S,Interval,evaluate,inverse,F
from bench import (np, BASE, DRAFT, prompts, roots, hidden, rebuild, quotient,
                   meta, HERE, digest, json, sha256, g)
from hidden import nonlinear, secants, select, HOLD
from matched import INDEPENDENT
assert digest(HERE/'CERTIFY.md')=='1ee96e212871ecd44450bd1fe515629e9e43dbe0da146cd2fdb0901543ef8ecd'
assert digest(HERE/'compare.json')=='e105abeded13d54a608a249e39d03746b28022ac6e509c683cce97ebbeb42b75'
RADIUS=F(1,1<<96)
FIRST=4_000_000
SECOND=10**13


def locate():
    cases=prompts()
    design=roots(cases,BASE['network'])
    taps,_=select(secants(design,DRAFT))
    assert taps.tolist()==[331,223,427,136,465,43,294]
    rng=np.random.default_rng(INDEPENDENT)
    for _ in range(8):
        b,sd,gain,drift,l,h,r,w=rng.uniform([.94,.45,-.42,-.1,-.2,-.2,.5,.075],
                                           [1.06,.7,.42,.1,.2,.2,1.75,.115])
        k=256*(sd/b)**2
        target=rebuild(BASE,[k,.5+8*drift/(b*k),.5+8*(gain+drift)/(b*k),r,l,h,w],b)
    y=np.array([hidden(target,cases,divmod(int(j),48)) for j in taps])
    x,_=nonlinear(design,DRAFT,taps,y)
    truth=quotient(target['core']['raw'])
    point=lambda v:[Interval.point(float(p)).lo for p in v]
    return design,taps.tolist()+[HOLD],point(truth),point(x)


def in_box(x):
    # These rational open bounds ensure lift at b=1 and the derivative bounds.
    limits=[(6800,7200),(49,50),(44,46),(100,150),(-20,20),(-20,20),(7,12)]
    return all(F(a,100)+RADIUS<F(v,S)<F(b,100)-RADIUS for v,(a,b) in zip(x,limits,strict=True))


def upper(x):
    assert x>=0
    # Dyadic floor increases by one unit to obtain a machine-readable upper bound.
    from math import nextafter,inf
    y=nextafter(float(x),inf)
    assert F(y)>=x
    return y


def bound(j):
    m,sign=inverse(j)
    invnorm=max(sum(abs(v) for v in row) for row in m)
    width=max(sum(F(e.radius(),S) for e in row) for row in j)
    err=invnorm*width
    assert invnorm<100000 and err<1
    return m,dict(inverse_norm=upper(invnorm),matrix_error=upper(width),orientation=sign,
                  inverse_defect=upper(err)),invnorm,err


def proof():
    design,taps,target,center=locate()
    assert in_box(target) and in_box(center)
    ref,j=evaluate(target,design,taps)
    _,target_cert,_,_=bound(j[:7])
    trials=[]
    for _ in range(5):
        assert in_box(center)
        f,j=evaluate(center,design,taps)
        m,cert,invnorm,err=bound(j[:7])
        gap=[a-b for a,b in zip(f,ref,strict=True)]
        resid=F(max(e.maximum() for e in gap[:7]),S)
        offset=resid*invnorm
        lipschitz=err+invnorm*SECOND*RADIUS
        trials.append(dict(**cert,output_residual=upper(resid),mapping_offset=upper(offset),
                           contraction=upper(lipschitz)))
        if offset<RADIUS/2 and lipschitz<F(1,2):
            break
        v=[e.mid() for e in gap[:7]]
        center=[c-round(sum(w*r for w,r in zip(row,v))) for c,row in zip(center,m)]
    assert offset<RADIUS/2 and lipschitz<F(1,2)
    assert target_cert['orientation']==1 and trials[-1]['orientation']==-1
    assert F(abs(target[6]-center[6]),S)-RADIUS>F(3,100)
    assert max(abs(gap[-1].lo),abs(gap[-1].hi))>0
    guard_lower=F(max(gap[-1].lo,-gap[-1].hi),S)-FIRST*RADIUS
    assert guard_lower>F(1,10000)
    return dict(**meta('CERTIFY.md','enclosure.py','certify.py','compare.json','hidden.py','matched.py'),
                seed=INDEPENDENT,index=7,rows=taps,fixed_bits=BITS,
                target_hash=sha256(g.codec.canonical(target)).hexdigest(),
                center_hash=sha256(g.codec.canonical(center)).hexdigest(),
                radius_exponent=-96,normalized_width_gap_over='3/100',
                last_preactivation_gap_over='1/10000',target_certificate=target_cert,
                second_preimage=trials,success=True)


if __name__=='__main__':
    print(json.dumps(proof(),indent=2,sort_keys=True,allow_nan=False))
