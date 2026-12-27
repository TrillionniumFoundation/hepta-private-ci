"""A triangular two-state invariant and an independent decimal reference."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
from functools import lru_cache

Q=1<<24
ETA=F(3,16)
AMAX=F(8000,79)
ZMAX=F(50800,471)+F(500,79)
BALANCE=F(7,2)+ETA*F(5,2)


def check(pred):
    if not pred:
        raise ValueError("renewal bound mismatch")


def proof():
    def drop(x):
        return x-x*x/2
    check(BALANCE==F(127,32))
    check(drop(F(1,40))*AMAX==F(5,2))
    check(drop(F(3,80))*(ZMAX-AMAX/16)==BALANCE)
    check(F(1,2)*(1+ETA)<AMAX<ZMAX<F(7,2)*125/3)
    return dict(ready=str(AMAX),weighted=str(ZMAX),radius=str(ZMAX/Q))


@lru_cache(maxsize=16384)
def slack(db,g,da):
    # In word units use the quantized matrix on the propagated error.
    # The one-step error includes all floors and state rounding.
    u=(Q-da)*AMAX-Q*F(5,2)
    v=(Q-db)*ZMAX-max(0,g+ETA*(da-db))*AMAX-Q*BALANCE
    return u/Q,v/Q


@lru_cache(maxsize=8192)
def physical(drive,clock):
    # Evaluate the integral as a divided difference of two exponentials.
    with localcontext() as ctx:
        ctx.prec=58
        x=D("0.825")-D(drive)
        y=max(x,D(0))
        z=(-y).exp()
        call=(1-z)**2*(D(469)/2474*(2+z)+D(2944)/11133*(3+2*z+z*z))
        call+=D(640)/3711*(y*z**4-(1-z))
        put=(1+3*y)*z**3
        hit=(D(5)/8+y/2)*z*z if x>=0 else 1-D(3)/8*(2*x).exp()
        call,put,hit=[min(D(1),max(D(0),n)) for n in (call,put,hit)]
        h=(1+19/(1+(-D(clock)).exp()))/20
        lam=D(1)/2+hit
        db=(-3*h/4).exp()
        da=(-lam*h).exp()
        integ=(db-da)/(lam-D(3)/4) if lam!=D(3)/4 else h*db
        g=3*hit*integ/16
        ready=1/(2*lam)
        b0=(1-db)*(3*call+9*put)/16+ready*(hit*(1-db)/4-g)
        return db,g,b0,da,ready*(1-da)


def replay(traces):
    peak=[D(0),D(0)]
    weight=D(0)
    diffs=[D(0)]*4
    count=0
    with localcontext() as ctx:
        ctx.prec=58
        for trace in traces:
            b,a=map(D,trace["initial"])
            for t,(x,c,iw,jw,fb,fa,ob,oa) in enumerate(trace["steps"]):
                db,g,r,da,s=physical(x,c)
                b,a=db*b+g*a+r,da*a+s
                check(0<=a<=1 and 0<=b<=1)
                for i,(f,d) in enumerate(zip([fb,fa,ob,oa],[b,a,b,a])):
                    diffs[i]=max(diffs[i],abs(D(f)-d))
                u=abs(iw-b*Q)
                v=abs(jw-a*Q)
                peak[0]=max(peak[0],u)
                peak[1]=max(peak[1],v)
                weight=max(weight,u+3*v/16)
                count+=1
    check(count==6144 and F(weight)<ZMAX and F(peak[1])<AMAX)
    return dict(points=count,word_peak=[float(v) for v in peak],weight_peak=float(weight),
                real_and_rk4=[float(v) for v in diffs])
