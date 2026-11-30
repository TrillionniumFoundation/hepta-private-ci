"""Verified real quadrature for the moderate-pole subset of the two-cell bridge."""
from fractions import Fraction
import json
import math
from pathlib import Path

import mpmath as mp
import numpy as np


def _legendre8(x):
    return (6435*x**8-12012*x**6+6930*x**4-1260*x**2+35)/128


def _nodes_weights(iv):
    # Exactly isolate the eight simple roots using rational arithmetic.
    def wrap(r):
        return iv.mpf(r.numerator)/r.denominator
    intervals=[]
    for approximate in np.polynomial.legendre.leggauss(8)[0]:
        center=Fraction.from_float(float(approximate))
        left,right=center-Fraction(1,10**10),center+Fraction(1,10**10)
        sign=_legendre8(left)>0
        assert (_legendre8(right)>0)!=sign
        for _ in range(96):
            middle=(left+right)/2
            if (_legendre8(middle)>0)==sign:
                left=middle
            else:
                right=middle
        if intervals:
            assert left>intervals[-1][1]
        intervals.append((left,right))
    pairs=[]
    for left,right in intervals:
        x=iv.mpf([wrap(left).a,wrap(right).b])
        derivative=(51480*x**7-72072*x**5+27720*x**3-2520*x)/128
        weight=2/((1-x*x)*derivative**2)
        pairs.append((x,weight))
    return pairs


def rigorous_tail(left,right,rho,target=1e-9):
    """Enclose log P(hit) by signed images and verified 8-point quadrature.

    Returns an unresolved status through an exception for image cutoffs,
    extremely narrow angular poles, or cases outside the fixed work budget.
    """
    iv=mp.iv
    saved=iv.dps
    try:
        iv.dps=55
        if not (-1<float(rho)<1 and len(left)==len(right)==2
                and all(x>0 and math.isfinite(x) for x in (*left,*right))):
            raise ValueError("Positive endpoints and nonsingular correlation required")
        rho=iv.mpf(float(rho))
        root=iv.sqrt(1-rho*rho)
        alpha=iv.atan2(root,-rho)
        h=iv.pi/alpha
        if h.b>4096:
            raise ValueError("Image count outside fixed budget")
        a,b=([iv.mpf(float(x)) for x in pair] for pair in (left,right))
        def polar(v):
            w=(v[0]-rho*v[1])/root
            return iv.sqrt(w**2+v[1]**2),iv.atan2(v[1],w)
        r,theta=polar(a);s,phi=polar(b)
        z=r*s
        rz=iv.sqrt(z)
        delta=theta-phi
        sigma=theta+phi
        single=[iv.exp(-2*x*y) for x,y in zip(a,b)]
        scale=max(p.a for p in single)
        k0=iv.exp(-2*z*iv.cos(delta/2)**2)
        total=iv.mpf(0)
        for rotate,beta in [(True,delta),(False,sigma)]:
            first=math.floor(float(((-iv.pi-beta)/(2*alpha)).a))-2
            last=math.ceil(float(((iv.pi-beta)/(2*alpha)).b))+2
            for k in range(first,last+1):
                if rotate and k==0:
                    continue
                angle=beta+2*k*alpha
                if abs(angle).a>iv.pi.b:
                    continue
                if abs(angle).b>=iv.pi.a:
                    raise ValueError("Angular branch includes an image cutoff")
                if not rotate and k in (-1,0):
                    term=single[0 if k==-1 else 1]
                else:
                    term=iv.exp(-2*z*iv.sin((angle+delta)/2)*iv.sin((angle-delta)/2))
                total+=-term if rotate else term
        L=10
        tail=2*k0*iv.exp(-iv.mpf(L*L)/2)
        if tail.b/scale>target/16:
            raise ValueError("Insufficient uniform Gaussian cutoff for requested tolerance")
        nodes=_nodes_weights(iv)
        error=tail
        panels=[]
        for beta,sign in [(delta,1),(sigma,-1)]:
            for v in (h*(iv.pi+beta),h*(iv.pi-beta)):
                # Distance of the angular pole to zero modulo 2 pi.
                # atan2(|sin v|, cos v) returns the principal distance [0,pi].
                d=iv.atan2(abs(iv.sin(v)),iv.cos(v))
                if d.a<=0:
                    raise ValueError("Unresolved angular pole at cutoff")
                # Center any complex circle on the real axis. Its radius R keeps
                # h*abs(Im x)/sqrt(z) <= d/2 and abs(Im x)/sqrt(z) <= pi/2.
                R=min(iv.mpf(.5).a,(rz*d/(2*h)).a,(rz*iv.pi/2).a)
                if R<=0:
                    raise ValueError("No positive analytic radius")
                amp=(k0*h*abs(iv.sin(v))*iv.exp(R**2/2)
                     /(4*iv.pi*rz*iv.sin(d/4)**2))
                N=max(1,math.ceil(2*L/float(R)))
                if N>1024:
                    raise ValueError("More than 1024 panels required for one angular term")
                width=iv.mpf(L)/N
                e=L*(width/R)**16*amp/(17*math.comb(16,8)**2)
                if e.b/scale>target/16:
                    raise ValueError("Analytic Gauss remainder exceeds target")
                error+=e
                panels.append(N)
                factor=k0*h*iv.sin(v)/(2*iv.pi*rz)
                def sinh(w):
                    return (iv.exp(w)-iv.exp(-w))/2
                s2=iv.sin(v/2)**2
                acc=iv.mpf(0)
                for j in range(N):
                    m=(j+iv.mpf('.5'))*width
                    for node,weight in nodes:
                        x=m+node*width/2
                        t=x/rz
                        integrand=(iv.exp(-2*z*sinh(t/2)**2)
                                   /(2*(sinh(h*t/2)**2+s2)))
                        acc+=weight*integrand
                total+=sign*factor*width/2*acc
        bounded=total+iv.mpf([-error.b,error.b])
        if bounded.a<=0:
            raise ArithmeticError("Positive hit probability unresolved")
        lo=float(np.nextafter(float(iv.log(bounded).a),-np.inf))
        hi=float(np.nextafter(float(iv.log(bounded).b),np.inf))
        return dict(low_log=lo,high_log=hi,resolved=hi-lo<=target,panels=panels,
                    remainder_relative=float((error/scale).b))
    finally:
        iv.dps=saved


if __name__=='__main__':
    root=Path(__file__).parent
    rows=json.loads((root/'spectral-bounds.json').read_text())
    for row in rows:
        if row['combined_resolved']:
            row['final_interval']=row['combined_interval']
            row['final_resolved']=True
            continue
        new=rigorous_tail(row['left'],row['right'],row['rho'])
        row['quadrature']=new
        lo,hi=row['combined_interval']
        row['final_interval']=[max(lo,new['low_log']),min(hi,new['high_log'])]
        assert row['final_interval'][0]<=row['final_interval'][1]
        row['final_resolved']=new['resolved']
        assert new['resolved']
        from bridge_tail import log_hit
        point=log_hit(row['left'],row['right'],row['rho'])['log_hit']
        assert row['final_interval'][0]<=point<=row['final_interval'][1]
    print(json.dumps(rows,indent=2))
