"""One-measurement overwrite. Exact rational polytope and quadratic certificates."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
from math import ceil, floor
import json
import sys
from implicit import finite as F, tube as T
from implicit.certify import bern


A,B,MU,NU=T.A,T.B,T.MU,T.NU
R=T.R0
K=Q('.94')
GAIN=Q('.55')
Q0=Q('.9867')
COST=Q('1.04')
INPUT=Q('.000002')
STEPS=700
M=(Q(1),Q('-.5'),Q('64.25'))
POLY=((Q('-.56'),Q('-.124')),(Q('-.56'),Q('.1784')),
      (Q(0),Q('.24')),(Q('.56'),Q('.24')),(Q('.56'),Q('-.124')))
SECTOR=(Q(1),Q('1.25')), (Q('-.000001'),Q('1.443'))


def energy(m,x,y):
    a,b,c=m
    return a*x*x+2*b*x*y+c*y*y


def pd(m):
    a,b,c=m
    return a>0 and a*c>b*b


def scaled_minus(p,m,n):
    return tuple(p*u-v for u,v in zip(m,n))


def form(g):
    a,c=g(Q(1),Q(0)),g(Q(0),Q(1))
    return a,(g(Q(1),Q(1))-a-c)/2,c


def quiet_metric():
    a,b,c,d=-2*A*(T.C1+T.R1),2*A,2*B*T.R1,-2*B
    w=(a-d)/2
    scale=-c-w*w/b
    return -c/scale,w/scale,b/scale


def model(c,l,k=K,boost=Q(0)):
    den=1+A*c-MU*l
    assert den>Q('.895')
    def apply(s,d,noise=Q(0)):
        mid=((1-k*A)*s+(MU+boost*A)*d+A*noise)/den
        return 2*mid-s,(1-NU)*d-NU*l*mid
    return apply


def check_metric(app,m,q,gain):
    g=form(lambda x,y:energy(m,*app(x,y)))
    assert pd(m) and pd(scaled_minus(q*q,m,g))
    assert energy(m,*app(0,0,1))<gain**2


def common():
    for k,r,_,dr in T.POLY:
        assert min(bern(k))>=1 and max(bern(k))<=Q('1.25')
        assert min(bern(r))>=Q('-1e-12')
        assert min(bern(dr))>=Q('-1.443') and max(bern(dr))<=Q('1e-6')
    x,y=Q(0),Q(0)
    assert pd(scaled_minus(COST**2,M,quiet_metric()))
    assert F.LOCAL<=Q('1e-11')
    assert M[0]==1 and M[2]<9**2
    for s,d in POLY:
        assert abs(s)<F.S_BOUND and abs(d+R)<F.H_BOUND
        assert energy(M,s,d)<Q('2.05')**2
        assert abs(K*s)+INPUT<F.U_BOUND
    for c,l in product(*SECTOR):
        step=model(c,l)
        check_metric(step,M,Q0,GAIN)
        for (s,d),e in product(POLY,(-INPUT,INPUT)):
            p,q=step(s,d,e)
            x=max(x,abs(p)+F.LOCAL)
            y=max(y,q+Q('.11')*max(-p,0)+Q('1.11')*F.LOCAL)
    assert x<Q('.538') and y<Q('.237')
    assert (1-NU)*Q('-.124')+NU*(Q('-1e-12')-R)-F.LOCAL>Q('-.124')
    # Per-step arbitrary additive coordinate error <= LOCAL. In M the two axes
    # have lengths 1 and sqrt(64.25), hence their sum is below 10.
    final=Q('2.05')*Q0**STEPS+(GAIN*INPUT+10*F.LOCAL)/(1-Q0)
    assert COST*final<T.REST_S
    # Local log-margin measurement, actuator residual, and coupling leakage.
    assert K*Q('1e-6')+Q('4e-7')+Q('1e-7')<=INPUT
    # Binary address via continuous products of bit or complement factors.
    # d<=32, at most 1e-9 absolute address error in each bit.
    leak=(1+Q('1e-9'))**32-1
    assert Q('.53')*leak<Q('1e-7')
    assert K*(Q('.56')+Q('1e-6'))<Q('.53')
    assert Q('.53')*(1+leak)<Q('.55')
    assert F.U_BOUND>=Q('.53')
    total=(1+Q('2e-9'))**32-1
    measured=Q('.006999')
    assert Q('.56')/(1-Q('.56'))+measured<Q('1.3')
    assert measured+Q('1.3')*total<T.READ_ERROR
    assert T.WRITE_ERROR+Q('1e-7')<=T.NOISE
    low=-T.relay(T.REST_S/(1-T.REST_S)+T.READ_ERROR,
                 T.REST_S/(1-T.REST_S)+T.READ_ERROR)
    high=-T.relay(Q(32,1032)-T.READ_ERROR,Q(0))
    # Arrival with both instrument and address tails.
    assert low+T.WRITE_ERROR+Q('.53')*leak<T.NOISE
    assert high-T.WRITE_ERROR-Q('.53')*leak>Q('.48')
    assert Q('.5')+T.WRITE_ERROR+Q('.53')*leak<Q('.52')
    return dict(max_abs_s_next=ceil(x*10**10),max_upper_face_next=ceil(y*10**10),
                quiet_norm_after_clear=ceil(COST*final*10**10),
                address_drive_error=ceil(Q('.53')*leak*10**10),
                address_read_error=ceil(Q('1.3')*total*10**10))


def phases():
    # All launch states and all states of every certified return block,
    # with independent additive errors in BOTH coordinates included.
    limits=[]
    def check(cur):
        s,h,v=cur
        a=Q(sum(abs(x) for x,y in v),T.SCALE)
        b=Q(sum(abs(y) for x,y in v),T.SCALE)
        lo,hi=s-a,s+a
        assert Q('-.551')<lo and hi<Q('.246')
        assert 0<h-b and h+b<Q('.298')
        limits.append((lo,hi,h-b,h+b))
    assert R+T.REST_H<Q('.298') and R-T.REST_H>0
    assert T.REST_S<Q('.246')
    assert -R>Q('-.124') and Q('.298')-R+Q('.11')*Q('.551')<Q('.24')
    low=(Q(0),R,[(T.integer(T.REST_S),0),(0,T.integer(T.REST_H))])
    check(low)
    cur=F.push(low,-Q(1,2),T.PULSE_WIDTH)
    for j in range(1,104):
        check(cur)
        if j<103:
            cur=F.push(cur)
    dx=T.RADIUS/T.STRIPS
    for i in range(T.STRIPS):
        center=-T.RADIUS+(2*i+1)*dx
        cur=(T.CENTER+center,T.I0+T.SLOPE*center,
             [(T.integer(dx),T.integer(dx*T.SLOPE)),(0,T.integer(T.WIDTH))])
        check(cur)
        for j in range(1,152):
            cur=F.push(cur)
            check(cur)
    n=10**10
    return dict(sets=len(limits),min_s=floor(min(p[0] for p in limits)*n),
                max_s=ceil(max(p[1] for p in limits)*n),
                min_h=floor(min(p[2] for p in limits)*n),
                max_h=ceil(max(p[3] for p in limits)*n))


def run():
    if not __debug__:
        raise RuntimeError('Assertions are part of this certificate')
    policy=common()
    input_sets=phases()
    base=F.run()
    return dict(base=base['source'],hold_noise=str(T.NOISE),input_bound=str(INPUT),
                additive_coordinate_error=str(F.LOCAL),clear_steps=STEPS,
                denominator=10**10,clear_bounds=policy,phase_bounds=input_sets)


if __name__=='__main__':
    data=run()
    p=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        p.write_text(json.dumps(data,indent=2)+'\n')
    else:
        assert json.loads(p.read_text())==data
    print(json.dumps(data,sort_keys=True))
