"""Analytic two-clock example with one physical waiting time and fixed cash flows."""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from math import exp,expm1
import sys,json,time,traceback
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
here=Path(__file__).resolve().parent


@dataclass(frozen=True)
class Clock:
    n:int
    @property
    def alpha(self):return 2.*(1.-1./self.n)
    @property
    def r(self):return self.alpha**2
    @property
    def rho(self):return exp(-self.r)
    @property
    def K(self):return (1.-self.rho)**self.n
    def z(self,x):return exp(-self.alpha*x/self.n)
    def u(self,x):return self.K-(self.z(x)-self.rho)**self.n
    def h(self,x):
        z=self.z(x)
        return self.r*(self.K+self.rho*(z-self.rho)**(self.n-2)*((2.-1./self.n)*z-self.rho))
    def C(self,b):return (1.-self.rho/self.z(b))**(self.n-1)
    def value(self,x,b):
        y=max(x,b)
        return self.u(y)+self.C(b)*exp(-self.alpha*y)
    def derivative(self,x,b):
        return self.alpha*exp(-self.alpha*x)*(self.C(x)-self.C(b))
    def regret_coefficient(self,x,b,d):
        h=self.h(b)-self.r*self.value(b,b)
        return .5*exp(-self.alpha*(x-b))*h/(1-exp(-self.r*d+self.alpha*b))


def green(c,b,x):
    """Direct killed resolvent, before any reset, x>=b."""
    k=c.alpha
    if x==b:return 0.
    def integrand(y):
        # exp(-k abs(x-y))-exp(-k(x+y-2b)), factored near the wall.
        return exp(-k*abs(x-y))*(-expm1(-2*k*(min(x,y)-b)))*c.h(y)/(2*k)
    return (quad(integrand,b,x,epsabs=1.e-12,epsrel=1.e-12)[0]+
            quad(integrand,x,np.inf,epsabs=1.e-12,epsrel=1.e-12)[0])


def evaluation(c,d,b,x):
    eta=exp(-c.r*d)
    M=(c.K+eta*green(c,b,0.))/(1.-eta*exp(c.alpha*b))
    return green(c,b,max(b,x))+M*exp(-c.alpha*(max(x,b)-b))


def solve(c,d):
    def residual(b):
        normal=quad(lambda u:exp(-c.alpha*u)*c.h(b+u),0.,np.inf,epsabs=1.e-12,epsrel=1.e-12)[0]
        return normal-c.alpha*evaluation(c,d,b,b)
    return brentq(residual,-2.05,-1.e-5,xtol=1.e-13)


def trial(c,d):
    root=solve(c,d)
    b=2*(d-1)
    eta=exp(-c.r*d)
    equality=abs(c.value(b,b)-c.K-eta*c.value(0.,b))
    errors=[]
    baseline=[]
    for x in [.25,0.,b+.01]:
        v=evaluation(c,d,root,x)
        errors.append(abs(v-c.value(x,b)))
        # A fixed rate r*2 per unit active and waiting time offsets two
        # discounted units, even across a random number of renewals.
        hx=exp(-c.alpha*(x-root))
        ha=exp(c.alpha*root)
        cycles=hx/(1-eta*ha)
        active=(1.-hx+cycles*eta*(1.-ha))/c.r
        waiting=cycles*(1.-eta)/c.r
        baseline.append(abs(2.*c.r*(active+waiting)-2.))
    alt=min(.04,-root*.25)
    best=c.value(.25,b)
    gaps=[evaluation(c,d,root+v,.25)-best for v in [-alt,alt]]
    step=1.e-5
    regret=evaluation(c,d,root+step,.25)-best
    ratio=regret/(step*step*c.regret_coefficient(.25,b,d))
    minimum=c.K-c.rho**c.n
    sens=None
    if min(abs(d-j) for j in [.25,.50,.75])<1e-10:
        h=1.e-5
        sens=(solve(c,d+h)-solve(c,d-h))/(2*h)
    ok=bool(max([*errors,*baseline,abs(b-root),equality])<1e-8 and min(gaps)>0.
           and abs(ratio-1.)<.003 and minimum>0. and (sens is None or abs(sens-2.)<1e-6))
    return dict(n=c.n,d=d,b=b,solved=root,wall_error=abs(b-root),matched=equality,
       value_error=max(errors),alternative_regrets=gaps,quadratic_ratio=ratio,slope=sens,
       sign_reversed_reward=-c.value(0.,b),stipend_reward=2.-c.value(0.,b),
       stipend_accounting_error=max(baseline),passed=ok)


def run():
    pin=here/'HETEROGENEOUS_MANIFEST.json'
    for f,h in json.loads(pin.read_text())['sources'].items():
        if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
    A,B=Clock(2),Clock(4)
    rows=[trial(c,float(t)) for c in (A,B) for t in np.linspace(.05,.95,21)]
    # The regular mesh includes .50. Also check the other requested derivative nodes.
    derivatives=[trial(c,t) for c in (A,B) for t in [.25,.5,.75]]
    ratios=[B.derivative(x,-1.)/A.derivative(x,-1.) for x in [-.95,-.50]]
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(),derivative_ratios=ratios,
                rows=rows,derivatives=derivatives,
                passed=all(r['passed'] for r in rows+derivatives) and abs(ratios[1]-ratios[0])>1.e-4)


if __name__=='__main__':
    start=time.perf_counter()
    dst=here/(sys.argv[1] if len(sys.argv)>1 else 'HETEROGENEOUS_RESULT.json')
    if dst.parent!=here:raise ValueError('local output only')
    with dst.open('x') as stream:
        try:r=run()
        except Exception:r=dict(passed=False,error=traceback.format_exc(limit=5))
        r['seconds']=time.perf_counter()-start
        json.dump(r,stream,indent=2,allow_nan=False)
    print(r['passed'],str(r.get('error'))[:600],r['seconds'])
    if not r['passed']:raise SystemExit(1)

