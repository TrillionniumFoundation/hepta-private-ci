"""Independent numerical verification of He--Xiong (2012) Eq. 12.

This is a research reference, not a trained neural model. All parameters use
the paper's units. The J-form is derived independently by integrating the
Gaussian first-passage kernel. It removes the apparent z-z_q singularity.
"""
from dataclasses import dataclass, replace, asdict
from math import exp, sqrt, log, pi
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr, log_ndtr
from scipy.integrate import quad


@dataclass(frozen=True)
class Parameters:
    r: float = .08
    delta: float = .02
    sigma: float = .23
    tax: float = .27
    alpha: float = .60
    liquidity: float = .01
    maturity: float = 1.
    coupon: float = 6.39
    principal: float = 61.68

    @property
    def q(self): return self.r + self.liquidity
    @property
    def a(self): return (self.r-self.delta-self.sigma**2/2)/self.sigma**2
    @property
    def z(self): return sqrt(self.a**2+2*self.r/self.sigma**2)
    @property
    def zq(self): return sqrt(self.a**2+2*self.q/self.sigma**2)
    @property
    def eta(self): return self.z-self.a
    @property
    def gamma(self): return self.z+self.a


def j_integral(s, k, d, x=0.):
    """Integral_0^infty exp(-s*t) Phi(k*d-(x+t)/d) dt.

    Analytic continuation works for every real s; s=0 is a removable
    singularity. A quadrature fallback near zero is a numerical oracle.
    """
    A = k*d-x/d
    if abs(s) < 1.e-8:
        return d*(A*ndtr(A)+exp(-A*A/2)/sqrt(2*pi))
    l1 = float(log_ndtr(A))
    l2 = -s*A*d+.5*s*s*d*d+float(log_ndtr(A-s*d))
    if l1 >= l2:
        difference = exp(l1)*(-np.expm1(l2-l1))
    else:
        difference = -exp(l2)*(-np.expm1(l1-l2))
    return difference/s


def components(x, T, p):
    if x < 0 or T <= 0:
        raise ValueError('Require survival-domain x>=0 and T>0.')
    d = p.sigma*sqrt(T)
    F = ndtr((-x-p.a*d*d)/d) + exp(-2*p.a*x+float(log_ndtr((-x+p.a*d*d)/d)))
    G = exp((-p.a+p.zq)*x+float(log_ndtr((-x-p.zq*d*d)/d))) + exp((-p.a-p.zq)*x+float(log_ndtr((-x+p.zq*d*d)/d)))
    return float(F), float(G)


def boundary(p):
    d = p.sigma*sqrt(p.maturity)
    If = j_integral(p.eta,-p.a,d)+j_integral(p.gamma,p.a,d)
    Ig = j_integral(p.z-p.zq,-p.zq,d)+j_integral(p.z+p.zq,p.zq,d)
    c = p.coupon/p.maturity
    face = p.principal/p.maturity
    A = (1-p.tax)*p.coupon+(1-exp(-p.q*p.maturity))*(face-c/p.q)
    numerator = A/p.eta+exp(-p.q*p.maturity)*(face-c/p.q)*If+c/p.q*Ig
    denominator = p.delta/(p.eta-1)+p.alpha/p.maturity*Ig
    return numerator/denominator


def debt(x, T, p, B):
    F, G = components(x,T,p)
    c = p.coupon/p.maturity
    face = p.principal/p.maturity
    return c/p.q+exp(-p.q*T)*(face-c/p.q)*(1-F)+(p.alpha*B/p.maturity-c/p.q)*G


def cashflow(x,p,B):
    return p.delta*B*exp(x)-(1-p.tax)*p.coupon+debt(x,p.maturity,p,B)-p.principal/p.maturity


def equity(x,p,B):
    """Exact Green representation evaluated by adaptive quadrature.

    Boundary is the analytically solved free boundary. Exponential growth is
    integrated symbolically, leaving only bounded F/G kernels in the tail.
    """
    c = p.coupon/p.maturity
    face = p.principal/p.maturity
    A = (1-p.tax)*p.coupon+(1-exp(-p.q*p.maturity))*(face-c/p.q)
    K = exp(-p.q*p.maturity)*(face-c/p.q)
    L = p.alpha*B/p.maturity-c/p.q
    tail0=p.delta*B*exp(x)/(p.eta-1)-A/p.eta
    tail1=quad(lambda t: exp(-p.eta*t)*(-K*components(x+t,p.maturity,p)[0]+L*components(x+t,p.maturity,p)[1]),0,np.inf,epsabs=1e-11)[0]
    lower=quad(lambda y: exp(-p.gamma*(x-y))*cashflow(y,p,B),0,x,epsabs=1e-11)[0]
    return (tail0+tail1+lower)/(p.sigma**2*p.z)


def run():
    p=Parameters(); B=boundary(p)
    validation={"parameters":asdict(p),"boundary":B}
    d=p.sigma*sqrt(p.maturity)
    js=[]
    for s in [0.,1e-7,-1e-7,-2.,.3,2.]:
        exact=j_integral(s,.7,d)
        numeric=quad(lambda x: exp(-s*x+float(log_ndtr(.7*d-x/d))),0,20,epsabs=1e-12)[0]
        js.append({"s":s,"analytic":exact,"quadrature":numeric,"abs_error":abs(exact-numeric)})
    validation["J_checks"]=js
    validation["J_max_abs_error"]=max(i['abs_error'] for i in js)
    validation["zero_liquidity_boundary"]=boundary(replace(p,liquidity=0.))
    validation["boundary_liquidity_curve"]=[{"liquidity":v,"boundary":boundary(replace(p,liquidity=v))} for v in [0.,.001,.01,.02,.05,.1]]
    validation["at_boundary"]={"F":components(0,1,p)[0],"G":components(0,1,p)[1],"debt":debt(0,1,p,B),"expected_debt":p.alpha*B/p.maturity,"equity":equity(0,p,B)}
    h=1e-4
    E0=equity(0,p,B); E1=equity(h,p,B); E2=equity(2*h,p,B)
    validation["one_sided_equity_x_derivative"]=(-3*E0+4*E1-E2)/(2*h)
    validation["equity_xx_at_boundary_from_pde"]=-2*cashflow(0,p,B)/p.sigma**2
    residuals=[]
    for x in [.01,.05,.2,.7,1.5]:
        ex=equity(x,p,B)
        ep=equity(x+h,p,B); em=equity(x-h,p,B)
        dx=(ep-em)/(2*h); dxx=(ep-2*ex+em)/(h*h)
        resid=.5*p.sigma**2*dxx+p.a*p.sigma**2*dx-p.r*ex+cashflow(x,p,B)
        residuals.append({"log_margin":x,"equity":ex,"pde_residual":resid})
    validation["equity_checks"]=residuals
    # Eq. 5 in log coordinates, including maturity direction.
    debt_res=[]
    for x,T in [(.01,.1),(.05,.4),(.2,1.),(.7,.6)]:
        value=debt(x,T,p,B)
        dx=(debt(x+h,T,p,B)-debt(x-h,T,p,B))/(2*h)
        dxx=(debt(x+h,T,p,B)-2*value+debt(x-h,T,p,B))/(h*h)
        dt=(debt(x,T+h,p,B)-debt(x,T-h,p,B))/(2*h)
        residual=.5*p.sigma**2*dxx+p.a*p.sigma**2*dx-dt-p.q*value+p.coupon/p.maturity
        debt_res.append({"log_margin":x,"T":T,"residual":residual})
    validation["debt_pde_checks"]=debt_res
    # The first-passage time density has a very different boundary derivative
    # from smooth-fit equity. F_x(0)<0 whereas E_x(0)=0.
    validation["first_passage_x_derivative_at_zero"]=(components(h,1,p)[0]-components(0,1,p)[0])/h
    validation["near_boundary_margin_sensitivity"]=[{"x":x,"F":components(x,1,p)[0],"E":equity(x,p,B)} for x in [0.,1e-4,1e-3,1e-2,.1]]
    validation["scope"]="Deterministic numerical validation only; no benchmark training or neural biological validity claimed."
    out=Path(__file__).with_name('he_xiong_validation.json')
    out.write_text(json.dumps(validation,indent=2))
    print(json.dumps(validation,indent=2))


if __name__=='__main__': run()
