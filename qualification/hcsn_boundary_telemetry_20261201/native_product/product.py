"""A product from the curvature of the genuine optimal equity at the default wall."""
import json
import math
import sys
from pathlib import Path
import mpmath as mp
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from finite_link import CELL,RANGE
A2=-CELL.source(0.)/CELL.variance


def independent_coefficients(degree):
    """Taylor ODE coefficients, with the finite-bond source evaluated in 70-digit precision."""
    mp.mp.dps=70
    val=lambda x:mp.mpf(str(x))
    sigma=val(CELL.params.volatility)
    r=val(CELL.params.rate)
    delta=val(CELL.params.dividend)
    m=val(CELL.params.maturity)
    mu=r-delta-sigma*sigma/2
    p=val(CELL.face)
    c=val(CELL.coupon)
    q=r+val(CELL.params.premium)
    boundary=val(CELL.boundary)
    A=c/q
    R=val(CELL.params.recovery)*boundary/m
    norm=lambda z:mp.erfc(-z/mp.sqrt(2))/2
    def hit(x,k):
        a=mp.sqrt(mu*mu+2*sigma*sigma*k)
        return sum(mp.exp((s*a-mu)*x/(sigma*sigma))*norm((-s*a*m-x)/(sigma*mp.sqrt(m))) for s in (-1,1))
    def source(x):
        bond=A+(p-A)*mp.exp(-q*m)*(1-hit(x,0))+(R-A)*hit(x,q)
        return delta*boundary*mp.exp(x)+bond-(1-val(CELL.params.tax))*val(CELL.params.annual_coupon)-p
    h=mp.taylor(source,mp.mpf(0),degree-2)
    a=[mp.mpf(0),mp.mpf(0)]
    for k,hk in enumerate(h):
        a.append((r*a[k]-mu*(k+1)*a[k+1]-hk)/(sigma*sigma*(k+2)*(k+1)/2))
    return a


def approx(z,e,bits,full):
    x=abs(z)*e
    funds=equities(x)
    if bits:
        # Unsigned fixed-point nearest level on a globally fixed, design-known price range.
        step=full/(2**bits-1)
        funds=np.rint(funds/step)*step
    return funds/(A2*e*e)


def equities(x):
    # Evaluate scalar reference once per distinct representable margin. Near-equal
    # IEEE coordinates are kept separate. Each row uses the same currency unit.
    unique,index=np.unique(np.asarray(x),return_inverse=True)
    return np.array([CELL.equity(float(v)) for v in unique])[index].reshape(np.shape(x))


def mult(x,y,epsilon,bits=0,mode="fixed",correction=1):
    full=CELL.equity(RANGE if mode=="fixed" else 2*epsilon)
    def pair(e):
        # Both signs of a rectified equity recover the even square; only one is nonzero.
        return (approx(x+y,e,bits,full)-approx(x-y,e,bits,full))/4
    if correction==1: return pair(epsilon)
    # Two scales share the SAME currency range / precision, including the adaptive arm.
    return 2*pair(epsilon/2)-pair(epsilon)


def main():
    a=independent_coefficients(18)
    refcheck={}
    for x in (.001,.005,.02,.04):
        t=mp.mpf(str(x))
        reference=float(sum(v*t**i for i,v in enumerate(a)))
        refcheck[x]=dict(ode=reference,native=CELL.equity(x),absolute_error=abs(CELL.equity(x)-reference))
    assert max(v["absolute_error"] for v in refcheck.values())<1e-8
    assert abs(float(a[2])-A2)<1e-10
    x,y=np.meshgrid(np.linspace(-1,1,201),np.linspace(-1,1,201))
    out=dict(ode=refcheck,coeffs=[str(v) for v in a[:7]],grid=x.size,rows=[])
    for e in (.32,.16,.08,.04,.02,.01,.005,.0025,.00125):
        for b in (0,4,8,12,16,24):
            for mode in (("fixed",) if not b else ("fixed","adaptive")):
                for p in (1,2):
                    z=mult(x,y,e,b,mode,p)
                    err=z-x*y
                    out["rows"].append(dict(scale=e,bits=b,mode=mode,order=p,
                        max=float(np.max(abs(err))),rms=float(np.sqrt(np.mean(err**2))),
                        distinct=int(np.unique(z).size)))
    generic=((x+y)**2-(x-y)**2)/4
    out["generic_square_max_error"]=float(np.max(abs(generic-x*y)))
    print(json.dumps(out,indent=2,allow_nan=False))

if __name__=="__main__":main()
