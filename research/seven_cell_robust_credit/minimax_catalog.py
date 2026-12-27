"""Distribution-free regret bounds in the finite three-atom catalog."""
from fractions import Fraction as F
from itertools import product
from math import isqrt
import json

from catalog_prior import parameters, BETA, L, S, check


W = 1<<192
GRID = 1<<22
Q = F(1,2*GRID)
SIZES = (1,3,6,12,24,48)
CATALOG = tuple(product((-9,9,-27,27,-53,53),(64,32),(-0.125,-0.15)))


def floor(x):
    return x.numerator//x.denominator


def box(*values):
    return F(floor(min(values)*W),W),F(-floor(-max(values)*W),W)


def point(x):
    return x,x


def add(a,b):
    return box(a[0]+b[0],a[1]+b[1])


def mul(a,b):
    return box(*(x*y for x,y in product(a,b)))


def bounds(r,den,gamma,j,x):
    # Derivatives with respect to the normalized jitter coordinate x.
    a,b,u,v = parameters(r,den,j)
    h = F(1,1024)
    t = add(point(F(r,128)),mul(point(h),x))
    c = add(point((a+b)/2),mul(point((b-a)/2),t))
    y = add(point((u+v)/2),mul(point((v-u)/4),t))
    slope = point((v-u)*h/4)
    dc = point((b-a)*h/2)
    second = point(F(0))
    g = F.from_float(gamma)
    for _ in range(10):
        k = add(point(BETA),mul(point(2*g),y))
        check(k[0]>0)
        second = add(mul(k,second),mul(point(2*g),mul(slope,slope)))
        slope = add(dc,mul(k,slope))
        y = add(c,mul(y,add(point(BETA),mul(point(g),y))))
    return slope,(-second[1]/2,-second[0]/2)


def sqrt_enclosure(n):
    m = isqrt(n*W*W)
    check(m*m<=n*W*W<(m+1)**2)
    return F(m,W),F(m+1,W)


def nearest(numer,n):
    a,b = sqrt_enclosure(n)
    l,h = F(numer)/(n+b),F(numer)/(n+a)
    val = floor(l+F(1,2))
    check(2*val-1<2*l<=2*h<2*val+1)
    return val


def slope_constant(n):
    k = nearest(1<<44,n)
    for t in range(n+1):
        check((k*t+GRID//2)//GRID==nearest(t*GRID,n))
    return k


def certify(r,den,gamma):
    # Enlarge the interval by one grid unit so both neighbors of the
    # two extreme single-atom optima are included.
    radius = 1+2*Q
    check(abs(r)*(S//128)+GRID+1<L)
    ds = [bounds(r,den,gamma,j,point(F(j)))[0] for j in (-1,0,1)]
    cs = [bounds(r,den,gamma,j,(-radius,radius))[1] for j in (-1,0,1)]
    lo,hi = min(s[0] for s in cs),max(s[1] for s in cs)
    err = max(abs(v) for d in ds for v in d)
    check(0<lo<=hi and err<lo/GRID)
    k = (lo+hi)/2
    delta = (2*(hi-lo)+err)/k

    def lower(x):
        check(delta/2<x)
        return x*x-delta*x-Q*Q-delta*Q

    def upper(x):
        return x*x+delta*x+delta*delta/4

    def down(x):
        return floor(x*10**12)

    def up(x):
        return -down(-x)

    rows = []
    for n in SIZES:
        a,b = sqrt_enclosure(n)
        limit = lower(1/(1+b))
        estimate = upper(1/(1+a)+Q)
        erm = lower(1/b-delta-Q)
        center = lower(F(1))
        check(0<limit<=estimate)
        rows.append(dict(n=n,minimax_floor=down(limit),shrink_ceiling=up(estimate),
                         factor_ceiling=up(estimate/limit),erm_floor=down(erm),
                         center_floor=down(center),wins=estimate<erm,
                         within_five_percent=20*estimate<=21*limit))
    return dict(r=r,den=den,gamma=gamma,curvature_1e30=[floor(lo*10**30),-floor(-hi*10**30)],
                scale_1e30=[floor(k*10**30),-floor(-k*10**30)],
                absolute_derivative_1e30=-floor(-err*10**30),
                normalized_error_1e12=up(delta),rows=rows)


def report():
    families = [certify(*args) for args in CATALOG]
    summary = []
    for i,n in enumerate(SIZES):
        data = [row["rows"][i] for row in families]
        summary.append(dict(n=n,at_most_105=sum(x["within_five_percent"] for x in data),
                            beats_erm=sum(x["wins"] for x in data),
                            min_floor=min(x["minimax_floor"] for x in data),
                            min_erm=min(x["erm_floor"] for x in data),
                            max_upper=max(x["shrink_ceiling"] for x in data),
                            worst_factor=max(x["factor_ceiling"] for x in data)))
    return dict(summary=summary,constants={n:slope_constant(n) for n in SIZES},
                normalized_units="1e-12",families=families)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,separators=(",",":")))
