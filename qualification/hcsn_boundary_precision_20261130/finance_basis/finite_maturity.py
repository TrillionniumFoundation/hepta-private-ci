"""Exact finite-maturity He–Xiong cell. Reproduce Table I and Fig. 2, using normal moments."""
from math import exp, expm1, inf, log, pi, sqrt
from scipy.integrate import quad
from scipy.special import ndtr
from scipy.optimize import brentq


def normal_tail(k, c, s, z):
    """Integral from z to infinity of exp(k*v)*Phi((c-v)/s)dv; compact finance grid."""
    u=(c-z)/s
    if abs(k)<1e-11:
        return s*(u*ndtr(u)+exp(-u*u/2)/sqrt(2*pi))
    return (exp(k*c+0.5*(k*s)**2)*ndtr(u+k*s)-exp(k*z)*ndtr(u))/k


def exp_moment(k, l, u):
    if u == inf:
        assert k<0
        return -exp(k*l)/k
    if abs(k)<1e-11:
        return u-l
    return exp(k*l)*expm1(k*(u-l))/k


def cell(xi=1.,m=1.,V=100.):
    r,d,sigma,alpha,P,C,pit,k=0.08,0.02,0.23,0.6,61.68,6.39,0.27,0.01
    q=r+xi*k
    mu=r-d-0.5*sigma**2
    s=sigma*sqrt(m)
    a=mu/sigma**2
    z=sqrt(a*a+2*r/sigma**2)
    h=sqrt(mu*mu+2*q*sigma**2)
    eta,gamma=z-a,z+a
    p,c=P/m,C/m
    D=exp(-q*m)*(p-c/q)
    def terms(h):
        return [((-mu+h)/sigma**2,-h*m),((-mu-h)/sigma**2,h*m)]
    # h=mu is also valid (even when mu<0) as exchange of the two terms.
    def hval(h,x):
        return sum(exp(a1*x)*ndtr((b1-x)/s) for a1,b1 in terms(h))
    def hmoment(h,t,l,u):
        total=0.
        for a1,b1 in terms(h):
            total+=normal_tail(t+a1,b1,s,l)
            if u<inf:
                total-=normal_tail(t+a1,b1,s,u)
        return total
    def af(t,l,u):
        return d*exp_moment(t+1,l,u)+alpha/m*hmoment(h,t,l,u)
    def kf(t,l,u):
        return ((1-pit)*C+p-c/q-D)*exp_moment(t,l,u)+D*hmoment(mu,t,l,u)+c/q*hmoment(h,t,l,u)
    B=kf(-eta,0,inf)/af(-eta,0,inf)
    def flow(x):
        return d*B*exp(x)-(1-pit)*C-p+c/q+D*(1-hval(mu,x))+(alpha*B/m-c/q)*hval(h,x)
    def equity(y):
        if y<=0: return 0.
        def f(t,l,u): return B*af(t,l,u)-kf(t,l,u)
        return 2/(sigma**2*(eta+gamma))*(exp(-gamma*y)*f(gamma,0,y)+exp(eta*y)*f(-eta,y,inf))
    y=log(V/B)
    F,G=hval(mu,y),hval(h,y)
    price=c/q+D*(1-F)+(alpha*B/m-c/q)*G
    Y=brentq(lambda z:c*(-expm1(-z*m))/z+p*exp(-z*m)-price,.000001,1.0)
    hfd=1e-4
    grad=(equity(y+hfd)-equity(y-hfd))/(2*hfd)
    curv=(equity(y+hfd)-2*equity(y)+equity(y-hfd))/(hfd*hfd)
    residual=mu*grad+0.5*sigma**2*curv+flow(y)-r*equity(y)
    # Independent quadrature of Green formula, finite log-distance 40 truncation; analytic tail for exp component.
    mult=2/(sigma**2*(eta+gamma))
    vint=quad(lambda x: exp(-gamma*(y-x))*(-expm1(-(eta+gamma)*x))*flow(x),0,y,epsabs=2e-12)[0]+quad(lambda x: exp(eta*(y-x))*(-expm1(-(eta+gamma)*y))*flow(x),y,40,epsabs=2e-12)[0]+d*B*exp(eta*y)*(-expm1(-(eta+gamma)*y))*exp(-(eta-1)*40)/(eta-1)
    return dict(m=m,xi=xi,B=B,y=y,E=equity(y),F=F,G=G,credit_bp=(Y-r)*1e4,Eq11_residual=residual,green_discrepancy=equity(y)-mult*vint,smooth_pasting_slope=(4*equity(hfd)-equity(2*hfd))/(2*hfd))
if __name__=='__main__':
    import json
    print(json.dumps([cell(xi,m) for m in (1.,6.) for xi in (0.,1.,2.)],indent=2))
