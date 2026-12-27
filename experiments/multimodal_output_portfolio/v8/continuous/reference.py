"""Independent count-tail and renewal checks using the historical ResetLaw."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr

LEGACY='c91f2a7b4a3a038b6d055940bcc75f438b11483f2aac5f5f7509f0226ac9b147'
# x,b,mu,sigma,T,r,decay
CASES=[
    [0.,.9946691033408503,1.219724278906761,.7115645187340334,.5,0.,.8],
    [-.2,1.,0.,.7,.8,.1,1.1],
    [-.2,1.,-.5,.7,.8,.1,1.1],
    [.15,.51,1.45,.45,1.1,.10,.7],
]
LIMIT=14


def remainder(par,K,tail):
    """Per-coordinate derivative bound on the omitted analytic series.

    See README for the density derivative and its Gaussian dominating sum.
    Assumes the first K terms remain exact. No rounding or quadrature claim.
    """
    x,b,m,s,t,r,lam=par
    g=b-r
    D=b-x+K*g
    c=1-max(0,m)*t/D
    A=1+abs(m)*t/D
    assert c>0 and K>=2 and lam>=0
    z=D/(s*math.sqrt(t))
    h=g/(s*math.sqrt(t))
    rho=math.exp(-c*c*h*(z+h/2))
    total=math.sqrt(2/math.pi)*math.exp(-.5*(c*z)**2)/c**2
    total*=((1+c**-2)/z+z)/(1-rho)+h*rho/(1-rho)**2
    C=max((1/g+1/D)*A,A*t/D,A*A/s,(1+(m*t/D)**2)/(2*t)+lam,t)
    a=abs(.33-.7*g)+.17
    return dict(timed_pay_bias=a*tail,gradient_component=a*C*total+.7*tail)


def legacy(file):
    assert hashlib.sha256(file.read_bytes()).hexdigest()==LEGACY
    spec=importlib.util.spec_from_file_location('archived',file)
    code=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    return code.ResetLaw


def cumulative(law,par,limit):
    x,b,m,s,t,r,lam=par
    dist=b-x
    kernel=law(b,r,m,s)
    count=kernel.expected_count(x,t,limit)
    val=x+m*t-(b-r)*count
    memory=0.
    for k in range(limit):
        D=dist+k*(b-r)
        # q = D/(sigma sqrt(tau)). The integrable change removes the 0 endpoint.
        def integrand(q):
            time=(D/(s*q))**2
            return math.sqrt(2/math.pi)*math.exp(-.5*(q-m*D/(s*s*q))**2-lam*(t-time))
        memory+=quad(integrand,D/(s*math.sqrt(t)),np.inf,epsabs=1e-13,epsrel=1e-13)[0]
    event2=kernel.count_tail(x,t,2)
    f=.7*val+.33*count+.12*event2
    return np.array([count,val,event2,kernel.count_tail(x,t/2,1),memory,f,f+.17*memory])


def finite_difference(law,par,limit,h):
    d=np.diag([h]*len(par))
    def f(x):
        return cumulative(law,x,limit)[-2:]
    return np.stack([((f(par-2*v)-f(par+2*v))+8*(f(par+v)-f(par-v)))/(12*h) for v in d],1)


def compute(law,par):
    x,b,m,s,t,r,lam=par
    kernel=law(b,r,m,s)
    ref=cumulative(law,par,LIMIT)
    gradient=finite_difference(law,par,LIMIT,2e-5)
    check=finite_difference(law,par,LIMIT+4,4e-5)
    error=float(np.max(abs(gradient-check)))
    assert error<2e-8
    g=b-r
    tail=kernel.count_sum_tail_bound(x,t,LIMIT)
    assert tail>0
    mass,pay=[],[]
    for n in range(LIMIT+1):
        mass.append(kernel.integrate_count(x,t,n,lambda v,j:1.)[0])
        pay.append(kernel.integrate_count(x,t,n,lambda v,j:.7*v+.33*j+.12*(j>=2))[0])
    assert abs(math.fsum(mass)-1)<1e-10 and abs(math.fsum(pay)-ref[-2])<1e-10
    # A single-hit end reset places all hit mass at r. Its mean follows from
    # the unnormalized first moment of the killed normal plus the reset atom.
    def killed(m0):
        w=s*math.sqrt(t)
        q=(b-m0)/w
        return m0*ndtr(q)-w*math.exp(-.5*q*q)/math.sqrt(2*math.pi)
    first=kernel.count_tail(x,t,1)
    image=math.exp(2*m*(b-x)/(s*s))
    vend=killed(x+m*t)-image*killed(2*b-x+m*t)+r*first
    # A small negative roundoff is possible near full mass; the upper bound
    # pertains to the analytic series, not quadrature or floating point error.
    return dict(parameters=par,expected=ref.tolist(),gradient=gradient.tolist(),
                gradient_stability=error,tail_bound=tail,voltage_series_bound=g*tail,
                analytic_remainder=remainder(par,LIMIT,tail),
                overflow=kernel.count_tail(x,t,LIMIT+1),event_probability=first,
                end_voltage=float(vend),mean_bias=float(vend-ref[1]),
                mass_error=abs(1-math.fsum(mass)),payoff_error=abs(math.fsum(pay)-ref[-2]))


def run(file):
    law=legacy(file)
    d=dict(source=LEGACY,limit=LIMIT,
           fields=['count','voltage','at_least_two','hit_by_half','memory','endpoint_pay','timed_pay'],
           rows=[compute(law,p) for p in CASES])
    print(json.dumps(d,allow_nan=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('historical_source',type=Path)
    run(parser.parse_args().historical_source)
