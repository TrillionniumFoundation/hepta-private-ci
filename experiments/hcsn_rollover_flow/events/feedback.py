"""B10: rigorous algebraic-loop audit on the actual stitched implicit HX table."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import factorial,isqrt,exp,expm1,hypot
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import brentq

from implicit import cell
from implicit.certify import bern, evaluate, forms, grid, outward, pack

DELTA, B, UMAX = Q(9,20), Q(27,4000), Q(53,100)
G, A, W = Q("2.222"), Q(".3"), Q(".2")
LO, HI = Q("-.26"), Q(".23")
TABLE = pack(cell.TABLE)
POLY = [forms(i,t[:4],t[4:]) for i,t in enumerate(TABLE)]
REST = evaluate(POLY[2060][1],Q(4,5))
ONE = (1/DELTA,Q(0),Q(0),Q(0))


def diff(p):
    """Derivative w.r.t. next fast state y. Local knot coordinate has slope 128."""
    return (128*p[1],256*p[2],384*p[3],Q(0))


def slope_polys(i):
    _,_,dc,dr = POLY[i]
    d = tuple(a+(b+c/(1+B))/2 for a,b,c in zip(ONE,dc,dr))
    h = tuple(a-b for a,b in zip(diff(d),d))
    return d,h


def jet(y):
    t = (y/2+Q(".05")+8)*256
    i = int(t)
    t -= i
    k,r,_,_ = POLY[i]
    u = y/DELTA+y*evaluate(k,t)/2+(evaluate(r,t)-REST)/(1+B)
    p,h = slope_polys(i)
    return u,evaluate(p,t),evaluate(h,t)


def expo(x):
    # exp(|x|) <= 1/(1-|x|). Taylor degree 20 with a uniform rational remainder.
    assert abs(x)<=A
    z = Q(1)
    for j in range(20,0,-1):
        z = 1+x*z/j
    err = A**21/factorial(21)/(1-A)
    return z-err,z+err


def square_root(x):
    scale = 10**36
    n = isqrt(x.numerator*scale**2//x.denominator)
    return Q(n,scale),Q(n+1,scale)


def sat(v):
    if v<0:
        a,b = sat(-v)
        return -b,-a
    if v<=A:
        return v,v
    a,b = square_root(W**2+(v-A)**2)
    return A+W*(v-A)/b,A+W*(v-A)/a


def sat_prime(v):
    x = max(Q(0),abs(v)-A)/W
    a,b = square_root(1+x*x)
    return 1/b**3,1/a**3


def local_gain(y):
    # D=U'(y)/exp(y)
    d = jet(y)[1]
    a,b = expo(-y)
    return d*a,d*b


def value(y,g=G,bias=Q(0),limit=False):
    u = jet(y)[0]
    lo,hi = (bias+g*(v-1) for v in expo(y))
    if limit:
        lo,hi = sat(lo)[0],sat(hi)[1]
    return u-hi,u-lo


def bracket(f,l,r,rounds=48):
    """Root enclosure by strict rational endpoint signs, with either orientation."""
    def sign(x):
        a,b = f(x)
        assert a<=b and (a>0 or b<0), (x,a,b)
        return a>0
    s = sign(l)
    assert sign(r)!=s
    for _ in range(rounds):
        m = (l+r)/2
        if sign(m)==s:
            l=m
        else:
            r=m
    return l,r


def gain_enclosure(l,r):
    # Global Lipschitz constant from the Bernstein sweep below.
    a,b = local_gain(l)
    return a-10*(r-l),b+10*(r-l)


def check_table():
    assert len(TABLE)==4096
    for left,right in zip(TABLE,TABLE[1:]):
        for k in (0,4):
            a,b,c,d = left[k:k+4]
            assert a+b+c+d==right[k] and b+2*c+3*d==right[k+1]
    for i,(k,r,dc,dr) in enumerate(POLY):
        assert min(bern(k))>=1 and min(bern(r))>=-Q("1e-11") and max(bern(r))<Q("1.73")
        assert min(bern(dc))>Q('.999') and min(bern(dr))>-Q('1.443')
        d,h = slope_polys(i)
        assert min(bern(d))>1
        if 2*grid(i)>HI or 2*grid(i+1)<LO:
            continue
        # |D'| < 6/(1-.3) < 10. There is one interior maximum and one corner minimum.
        assert max(map(abs,bern(h)))<6
        if i<2048 or i>2053:
            assert max(bern(h))<0
        elif i<2053:
            assert min(bern(h))>0
        else:
            assert evaluate(h,0)>0>evaluate(h,1) and max(bern(diff(h)))<0
    # If both time scales are divided by n>=2, the same rest-to-end
    # observation convention has a unique solution for the bounded example.
    half_bound = 2/DELTA+(Q(".999")-Q("1.443"))/2
    assert half_bound*min(-LO,HI)>UMAX
    assert half_bound*(1-HI)>Q("3.25")>G
    assert jet(LO)[0]<-UMAX and jet(HI)[0]>UMAX and jet(Q(0))[0]==0
    def exact(i,z):
        def check(t):
            u = jet(t)[i]-z
            return u,u
        return check
    left=bracket(exact(0,-UMAX),LO,Q("-.25"))
    right=bracket(exact(0,UMAX),Q(".22"),HI)
    peak=bracket(exact(2,Q(0)),2*grid(2053),2*grid(2054))
    valley=(Q("-.1"),)*2
    zero=(Q(0),)*2
    pieces={"lower":left,"corner":valley,"peak":peak,"rest":zero,"upper":right}
    gains={k:gain_enclosure(*v) for k,v in pieces.items()}
    assert gains["lower"][0]>Q("2.65")
    assert gains["upper"][0]>Q("2.02") and gains["upper"][1]<Q("2.03")
    assert Q("2.214")<gains["rest"][0]<=gains["rest"][1]<Q("2.215")
    assert Q("2.216")<gains["corner"][0]<gains["corner"][1]<G
    assert G<gains["peak"][0]<gains["peak"][1]<Q("2.23")
    assert jet(Q(0))[2]<0
    return {k:dict(y=outward(v,13),gain=outward(gains[k],12)) for k,v in pieces.items()}


def isolate():
    # For the raw loop, Rolle allows at most 4 roots. Exhibit them all.
    roots=[bracket(value,Q(a),Q(b)) for a,b in
           [("-.12","-.1"),("-.1","-.085"),("-.085","-.068")]]+[(Q(0),Q(0))]
    # Every old root lies in the identity portion of the limiter.
    assert G*(1-expo(Q("-.12"))[0])<A and G*(expo(Q(".126"))[1]-1)<A
    # Saturation cannot create a negative root below -.12. On [.126,.15]
    # bound F by its left endpoint and v-S(v) by its right endpoint.
    assert value(Q("-.12"))[1]<0 and value(Q(".126"))[1]<-Q(".006")
    x,z=(G*(e-1) for e in expo(Q(".15")))
    assert x>A and z-sat(z)[0]<Q(".003") and G*sat_prime(x)[1]<Q("1.96")
    assert jet(Q(".22"))[0]>A+W
    roots.append(bracket(lambda y:value(y,limit=True),Q(".15"),Q(".22")))
    entries=[]
    for j,(a,b) in enumerate(roots):
        d0,d1 = gain_enclosure(a,b)
        p0,p1 = Q(1),Q(1)
        if j==4:
            p0=sat_prime(G*(expo(b)[1]-1))[0]
            p1=sat_prime(G*(expo(a)[0]-1))[1]
        m0,m1=G*p0/d1,G*p1/d0
        assert (m1<1 if j%2==0 else m0>1)
        drives=jet(a)[0],jet(b)[0]
        assert -UMAX<drives[0]<=drives[1]<UMAX
        entries.append(dict(y=outward((a,b),13),drive=outward(drives,13),
                            multiplier=outward((m0,m1),12),attracts=m1<1))
    # Bracket both branches of the exact resting fold at small negative bias.
    crit=jet(Q(0))[1]
    assert value(Q("-.2"),crit)[1]<-Q(".001")
    assert value(Q(".2"),crit)[1]<-Q(".001")
    return entries


def numeric(entries):
    """Floating cross-check via the original inverse controller and forward solver."""
    def response(y):
        return tuple(float(x) for x in cell.prescribe(0.,cell.R0,y,.45,1.))
    def limit(v):
        return np.where(abs(v)<=.3,v,np.sign(v)*(.3+.2*(abs(v)-.3)/np.hypot(.2,abs(v)-.3)))
    def evaluate(y,g=float(G),bias=0.):
        return response(y)[0]-float(limit(bias+g*expm1(y)))
    seeds=[(-.12,-.10),(-.10,-.085),(-.085,-.068),(-.04,.04),(.15,.22)]
    checks=[]
    for interval,expected in zip(seeds,entries,strict=True):
        root=lambda b:brentq(lambda y:evaluate(y,bias=b),*interval,xtol=1.e-15)
        y=root(0.)
        v=float(G)*expm1(y)
        applied=float(limit(v))
        t,h=cell.step(0.,cell.R0,applied,.45,1.)
        _,_,dc,dr=cell.channels(y/2)
        slope=1/.45+(dc+dr/1.00675)/2
        p=(1.+(max(abs(v)-.3,0.)/.2)**2)**(-1.5)
        db=p/(slope-float(G)*exp(y)*p)
        fd=(root(1.e-8)-root(-1.e-8))/2.e-8
        match=abs(y-np.mean(list(map(float,expected["y"]))))
        gap=max(abs(t-y),abs(h-response(y)[1]))
        assert match<2.e-11 and gap<2.e-13 and abs(fd-db)<2.e-5*(1.+abs(db))
        checks.append(dict(y=y,h=float(h),db=float(db),finite_diff=fd,
                           difference_from_midpoint=float(match),replay_error=float(gap)))
    # All components feed the forward solver. Every iteration starts from the
    # same physical state; only the candidate end quotes change.
    x=np.array([[-.14,-.078,.01,-.14],[-.14,-.078,.01,-.078]])
    snapshots={}
    for n in range(20001):
        if n in (0,100,1000,19999,20000):
            snapshots[str(n)]=x.tolist()
        if n<20000:
            x,_=cell.step(0.,cell.R0,limit(float(G)*np.expm1(x[::-1])),.45,1.)
    y1,y3,y5=[float(np.mean(list(map(float,entries[i]["y"])))) for i in (0,2,4)]
    target=np.array([[y1,y3,y5,y1],[y1,y3,y5,y3]])
    assert abs(x-target).max()<2.e-8
    assert abs(np.array(snapshots["19999"])-target[::-1]).max()<2.e-8
    # At the resting fold the unbounded formula is still below the shoulder
    # in the neighborhood being probed, so direct evaluation of the raw map suffices.
    folds=[]
    critical=float(jet(Q(0))[1])
    for b in (-1.e-5,-1.e-7,-1.e-9):
        def raw(t):
            return response(t)[0]-critical*expm1(t)-b
        roots=[]
        for a,z in [(-.2,0.),(0.,.2)]:
            y=brentq(raw,a,z,xtol=1.e-15)
            _,_,dc,dr=cell.channels(y/2)
            db=1/(1/.45+(dc+dr/1.00675)/2-critical*exp(y))
            roots.append(dict(y=y,db=float(db)))
        folds.append(dict(bias=b,roots=roots))
    # Two substeps with endpoint feedback, starting the physical state at rest.
    z=np.array([[-.12,.15],[.15,-.12]])
    y0,h0=np.zeros_like(z),np.full_like(z,cell.R0)
    for _ in range(2):
        for _ in range(100):
            z,t=cell.step(y0,h0,limit(float(G)*np.expm1(z[::-1])),.225,1.,eps=.00675)
        y0,h0=z,t
    err=float(max(abs(z).max(),abs(t-cell.R0).max()))
    assert err<1.e-12
    return dict(roots=checks,iterations=snapshots,folds=folds,half_error=err)


def run():
    critical=check_table()
    roots=isolate()
    return dict(source=cell.DIGEST,joined=sha256(cell.TABLE.astype("<f8").tobytes()).hexdigest(),
                critical=critical,rest_gain=str(jet(Q(0))[1]),
                rest_curvature=str(jet(Q(0))[2]),intervals=roots,numeric=numeric(roots))


def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:
            compare(a[k],b[k])
    elif isinstance(a,list):
        for x,y in zip(a,b,strict=True):
            compare(x,y)
    elif isinstance(a,float):
        assert abs(a-b)<2.e-6*(1.+abs(b)),(a,b)
    else:
        assert a==b


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Requires enabled assertions")
    dest=Path(__file__).with_suffix(".json")
    result=run()
    if "--write" in sys.argv:
        dest.write_text(json.dumps(result,indent=2)+"\n")
    compare(result,json.loads(dest.read_text()))
    print("Verified critical gains, 4 raw roots, 5 bounded roots, and a period-two iteration.")
