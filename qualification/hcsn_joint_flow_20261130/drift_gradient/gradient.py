"""Path-event parameter derivatives under bounded drift perturbations."""
from pathlib import Path
import json
import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr, ndtr
from scipy.stats import norm

LEVEL, SIGMA, TIME, MID, SPEED, SLOPE=.42,.45,.85,.32,.22,.36


def cdf_and_speed_gradient(x,t,b):
    if x<=0: return 1., 0.
    sd=SIGMA*np.sqrt(t)
    z=(b*t-x)/sd
    reflected=np.exp(2*b*x/SIGMA**2+log_ndtr(-(b*t+x)/sd))
    return ndtr(z)+reflected,2*x*reflected/SIGMA**2


def adaptive(theta,epsilon,eta):
    b=SPEED+SLOPE*theta
    first,dfirst=cdf_and_speed_gradient(LEVEL,MID,b)
    def integrands(y):
        sd=SIGMA*np.sqrt(MID)
        killed=norm.pdf((y-b*MID)/sd)/sd*(-np.expm1(-2*LEVEL*(LEVEL-y)/sd**2))
        # The feedback is held constant after MID; terms are functions of the
        # observed location, so differentiate at fixed y in the path likelihood.
        second=b+SIGMA*(epsilon*np.tanh(4*y)+theta*eta*np.cos(3*y))
        f,df=cdf_and_speed_gradient(LEVEL-y,TIME-MID,second)
        dsecond=SLOPE+SIGMA*eta*np.cos(3*y)
        return killed*f,killed*(SLOPE*(y-b*MID)/SIGMA**2*f+df*dsecond)
    I=[quad(lambda y:integrands(y)[j],-np.inf,LEVEL,epsabs=1e-11,epsrel=1e-11)[0] for j in range(2)]
    return first+I[0],dfirst*SLOPE+I[1]


def study():
    base,df=cdf_and_speed_gradient(LEVEL,TIME,SPEED)
    grad0=df*SLOPE
    rows=[]
    for eps in (.02,.10,.30):
        for eta in (0.,.05,.30):
            v,g=adaptive(0.,eps,eta)
            h=2e-5
            finite=(adaptive(h,eps,eta)[0]-adaptive(-h,eps,eta)[0])/(2*h)
            # Perturbations only occur after MID. Reference score includes all time.
            horizon=TIME-MID
            M0=abs(SLOPE)/SIGMA
            bound=np.sqrt(np.expm1(eps**2*horizon))*M0*np.sqrt(TIME)+eta*np.sqrt(horizon)+M0*eps*horizon
            assert abs(g-finite)<1e-7 and abs(g-grad0)<=bound+1e-10
            rows.append(dict(epsilon=eps,eta=eta,hit=v,true_derivative=g,finite_difference=finite,
                             gap_to_frozen_gradient=abs(g-grad0),analytic_bound=bound))
    counter=[]
    for eps in (.1,.03,.01,.003):
        # b(theta)=SPEED+SIGMA*eps*sin(theta/eps^2); frozen model is constant.
        limits=[cdf_and_speed_gradient(LEVEL,TIME,SPEED+s*SIGMA*eps)[0] for s in (-1,1)]
        counter.append(dict(epsilon=eps,uniform_probability_gap=max(abs(x-base) for x in limits),
                            derivative_difference_at_zero=df*SIGMA/eps))
    baseline=adaptive(0.,0.,0.)
    assert abs(base-baseline[0])<1e-11 and abs(grad0-baseline[1])<1e-11
    return dict(frozen_hit=base,frozen_derivative=grad0,quadrature_rows=rows,counterexamples=counter)


if __name__=="__main__":
    (Path(__file__).parent/"results.json").write_text(json.dumps(study(),indent=2)+"\n")
