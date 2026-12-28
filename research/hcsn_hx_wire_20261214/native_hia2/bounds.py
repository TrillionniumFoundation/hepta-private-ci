"""Rational Bernstein enclosures of the *frozen* Q27 fields and reachable state."""
from fractions import Fraction as F
from math import comb
import json
from .generate import Q, ROOT, quant

LSB = F(1,Q)
E = LSB/2
Z = quant(1.6)*LSB


def interval(a, depth=4):
    """Use de Casteljau bisection of an exact Bernstein vector on [0,1]."""
    if depth == 0:
        return min(a), max(a)
    left, right = [a[0]], [a[-1]]
    while len(a)>1:
        a = [(x+y)/2 for x,y in zip(a,a[1:])]
        left.append(a[0])
        right.append(a[-1])
    u,v = interval(left, depth-1)
    w,z = interval(right[::-1], depth-1)
    return min(u,w), max(v,z)


def enclosure(coef, derivative):
    # p(w)=(Z*w)^2 sum_j c_j (5*Z*w/4-1)^j. For p_x divide p_w by Z.
    n = len(coef)+1
    a = [F(0)]*(n+1)
    for j, c in enumerate(coef):
        for i in range(j+1):
            a[i+2] += c*Z**2 * comb(j,i) * (5*Z/4)**i * (-1)**(j-i)
    if derivative:
        a = [i*a[i]/Z for i in range(1,len(a))]
        n -= 1
    return interval([sum(a[i]*F(comb(j,i),comb(n,i)) for i in range(j+1))
                     for j in range(n+1)])


def certify(poly):
    info = {}
    for name in ('call', 'panic'):
        c = [k*LSB for k in poly[name]]
        n = len(c)-1
        b = [sum(map(abs,c)),
             sum(i*abs(a) for i,a in enumerate(c)),
             sum(i*(i-1)*abs(a) for i,a in enumerate(c))]
        # Dual Horner at rounded t. The extra b1,b2 bound perturbing t by E.
        aerr = E*(n+b[1])
        derr = E*(n*(n+1)//2+b[2])
        verr = Z**2*aerr+(1+Z)*E
        serr = Z*(2*aerr+5*Z*derr/4+F(9,4)*E)+E
        # |t| <= 1+E before rounding, <= 1 after rounding. Account for
        # (1+E)^n if the extreme right endpoint slightly exceeds +1.
        factor = (1+E)**n
        verr *= factor
        serr *= factor
        vl,vh = enclosure(c, False)
        dl,dh = enclosure(c, True)
        if name == 'panic':
            vl, vh, dl, dh = 1-vh, 1-vl, -dh, -dl
        # Separate envelope for Horner intermediates, in Q27 units.
        hv = b[0]+n*E
        hd = b[1]+(n*(n+1)//2)*E
        upper = max(hv, hd, Z*(Z*hv+E)+E, Z*(2*hv+5*(Z*hd+E)/4+E)+E)
        assert upper < 500   # 2^63 / 2^54 = 512, covers raw product + half ULP
        assert vl-verr > F(-1,1000) and vh+verr < F(1001,1000)
        assert dl-serr > -2 and dh+serr < 2
        info[name] = dict(value=[vl-verr,vh+verr], slope=[dl-serr,dh+serr],
                          round_value_bound=verr, round_slope_bound=serr,
                          internal_abs_bound=upper)
    q = lambda x: quant(x)*LSB
    p0,c0 = poly['p0']*LSB, poly['c0']*LSB
    g,k,D,u,rho = map(q,[.65,.8,.32,.45,.65])
    lo,hi = info['panic']['value']
    r0,r1 = g*(lo-p0)-E,g*(hi-p0)+E
    # A convex combination rounded to a lattice containing both endpoints
    # remains between them. Starting a=0 remains in [r0,r1].
    assert r0<=0<=r1
    cl,ch = info['call']['value']
    x0,x1 = D-k*(ch-c0)+r0-r1-u-2*E,D-k*(cl-c0)+r1-r0+u+2*E
    m = 4*max(D-x0,x1-D)+2*E/rho
    assert -2 < x0 <= D <= x1 < Z and m<8
    # tanh: |arg| <= 10 before /16. Padé numerator <= 1.05, denominator >= 1.
    # The four doublings keep |v| < 2 and the final projection is [-1,1].
    ymax = F(5,8)**2+E
    assert 1+ymax*(q(105/945)+ymax*q(1/945)+E)+E < F(105,100)
    assert 1/(1-E)<2
    info['invariant'] = dict(x=[x0,x1],a=[r0,r1],wire_abs=m)
    return info


if __name__ == '__main__':
    print(json.dumps(certify(json.loads((ROOT/'fit.json').read_text())),
                     default=float, indent=2))
