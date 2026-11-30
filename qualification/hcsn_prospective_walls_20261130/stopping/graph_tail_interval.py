"""Interval certificate for the reference contract's exponential graph-hop moment."""
from pathlib import Path
import json
import sys

from mpmath import iv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_hx_obstacle_interval"))
from classify import boundary, bounds, normal, ROOT_TWO_PI


def certify(n=256):
    r,delta,sig,m,q,tax,alpha,C,P=map(iv.mpf,(".08",".02",".23","1",".09",".27",".6","6.39","61.68"))
    v=sig*sig
    shift=iv.mpf(".06")
    mu=r-delta-v/2
    a=mu/v
    c,p=C/m,P/m
    def stationary(extra):
        return boundary(delta,m,sig,alpha,q-r,False,r=r,total_p=P,total_c=C,tax=tax-extra/C)
    wall=stationary(0)
    half=iv.mpf(".25")
    f0=(stationary(half)-stationary(-half))/(2*half)
    R=alpha*wall/m
    s=r-shift
    z=iv.sqrt(mu**2+2*v*s)/v
    zq=iv.sqrt(mu**2+2*v*q)/v
    curv=-2*(delta*wall-(1-tax)*C+R-p)/v
    def cdf(x):
        return iv.mpf([normal(x.a).a,normal(x.b).b])
    def pdf(x):
        return iv.exp(-x**2/2)/ROOT_TWO_PI
    width=iv.pi/(2*n)
    feedback=iv.mpf(0)
    for j in range(n):
        theta=iv.mpf([(j*width).a,((j+1)*width).b])
        rt,rT=iv.sqrt(m)*iv.sin(theta),iv.sqrt(m)*iv.cos(theta)
        t,T=rt**2,rT**2
        A=sig*iv.exp(-mu**2*t/(2*v))/ROOT_TWO_PI-rt*z*v*iv.exp(s*t)*cdf(-z*sig*rt)
        u,x=a*sig*rT,zq*sig*rT
        Fx=-2*pdf(u)/sig-2*a*rT*cdf(u)
        Gx=-a*rT+zq*rT*(1-2*cdf(x))-2*pdf(x)/sig
        B=rT*R-(iv.exp(-q*T)*(c/q-p)*Fx+(R-c/q)*Gx)
        feedback+=width*iv.exp(-(q-shift)*t)*A*B*(4/v)
    denominator=curv+feedback
    if not denominator>0:
        raise ArithmeticError("exponential moment not certified")
    ratio=wall*(a+z)/(s*denominator*f0)
    if not ratio<4:
        raise ArithmeticError(bounds(ratio))
    eye = iv.eye(4)
    cycle = iv.matrix(4,4)
    for i in range(4):
        cycle[i,(i+1)%4] = 1
    jump = iv.mpf("1.1")
    G = iv.mpf("1.5")
    cycle = eye + jump/G*(cycle-eye)
    u = iv.matrix([1,-1,0,0])/iv.sqrt(2)
    v0 = iv.matrix([1,1,-2,0])/iv.sqrt(6)
    w0 = iv.matrix([1,1,1,-3])/iv.sqrt(12)
    proj = iv.ones(4,4)/4
    defective = eye + (jump*(proj-eye)+iv.mpf(".165")*(u*v0.T+v0*w0.T))/G
    mixing = {}
    for name,P0,limit in (("cycle",cycle,".43"),("defective",defective,".02")):
        P4 = P0**4
        ds = [sum(abs(P4[i,k]-P4[j,k]) for k in range(4))/2 for i in range(4) for j in range(4)]
        tv = iv.mpf([max(x.a for x in ds),max(x.b for x in ds)])
        if not tv < iv.mpf(limit):
            raise ArithmeticError(bounds(tv))
        mixing[name] = bounds(tv)
    return dict(panels=n,static_wall=bounds(wall),static_gain=bounds(f0),
                denominator_at_minus_dot06=bounds(denominator),
                normalized_gain_at_minus_dot06=bounds(ratio),upper_bound=4,
                four_hop_total_variation=mixing)


if __name__=="__main__":
    print(json.dumps(certify(),indent=2))
