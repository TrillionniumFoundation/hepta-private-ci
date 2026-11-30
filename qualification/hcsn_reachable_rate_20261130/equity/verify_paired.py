"""Reproduce conditional first-arrival checks. Run from any directory."""
import json
from math import acos, cos, exp, erf, log, pi, sqrt
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from paired_passage import independent_pair, single_passage, wedge_survival


def images(a, sides):
    """Independent finite-image integral over an absorbing wedge, angle pi/sides."""
    alpha = pi/sides
    rho = -cos(alpha)
    radius = a*sqrt(2/(1+rho))
    def ray(theta,theta_image):
        u = radius*cos(theta-theta_image)
        return exp(-0.5*radius**2)/(2*pi)*(1+u*sqrt(2*pi)*exp(u*u/2)*ndtr(u))
    def density(theta):
        return sum(ray(theta,2*k*alpha+alpha/2)-ray(theta,2*k*alpha-alpha/2)
                   for k in range(sides))
    return quad(density,0.,alpha,epsabs=1e-14)[0]


def bridge_bounds(a, rho, paths=60000, steps=64, seed=1):
    """Conditional bounds for the joint survival of two correlated Brownian bridges."""
    rng = np.random.default_rng(seed)
    dt = 1/steps
    x = np.full((2,paths),a)
    lower = np.ones(paths)
    upper = np.ones(paths)
    for _ in range(steps):
        z = rng.normal(size=x.shape)
        z[1] = rho*z[0]+sqrt(1-rho*rho)*z[1]
        new_x = x+sqrt(dt)*z
        # Any component outside at either endpoint makes its marginal crossing certain.
        marginal = np.where((x>0)&(new_x>0),np.exp(-2*np.maximum(x*new_x,0)/dt),1.)
        lower *= np.maximum(1-np.sum(marginal,axis=0),0)
        upper *= 1-np.max(marginal,axis=0)
        x = new_x
    return float(np.mean(lower)),float(np.mean(upper))


def verify():
    rows = []
    for mu in (-.2,0,.03355,.2):
        for sigma in (.15,.23,.5):
            for horizon in (.125, 1., 3.):
                for ratio in (.03,.25,.8,1.8):
                    x = ratio*sigma*sqrt(horizon)
                    step = 1e-5*sigma*sqrt(horizon)
                    val,deriv = independent_pair(x,mu,sigma,horizon)
                    fd = (independent_pair(x+step,mu,sigma,horizon)[0]
                          -independent_pair(x-step,mu,sigma,horizon)[0])/(2*step)
                    rows.append([abs(val-(1-single_passage(x,mu,sigma,horizon)[1]**2)),abs(fd-deriv)])
                assert independent_pair(0,mu,sigma,horizon)==(1,0)
                assert independent_pair(-.2,mu,sigma,horizon)==(1,0)
    max_algebra, max_fd = np.max(rows,axis=0)
    assert max_algebra<1e-14 and max_fd<1e-7
    wedges = []
    for rho in (-.75,-.5,0.,.5,.9,.99):
        p = pi/acos(-rho)
        exponent = log(wedge_survival(.002,rho)/wedge_survival(.001,rho))/log(2)
        assert abs(p-exponent)<8e-6
        wedges.append(dict(rho=rho,predicted_contact_power=p,observed_power=exponent))
    image_errors = [abs(wedge_survival(a,-cos(pi/n))-images(a,n))
                    for n in (2,3,4) for a in (.02,.12,.3,.6,.9)]
    indep_errors = [abs(wedge_survival(a,0.)-erf(a/sqrt(2))**2) for a in np.geomspace(.001,2.,61)]
    assert max(image_errors)<3e-13 and max(indep_errors)<1e-13
    bridges=[]
    for i,rho in enumerate((-.5,0.,.5,.9)):
        lower,upper=bridge_bounds(.65,rho,seed=911+i)
        exact=wedge_survival(.65,rho)
        # One-sided bounded-mean Hoeffding, union over eight sample bounds at 99%.
        hw=sqrt(log(8/.01)/(2*60000))
        assert lower-hw<=exact<=upper+hw
        bridges.append(dict(rho=rho,exact=exact,bridge_lower_mean=lower,bridge_upper_mean=upper,
                            simultaneous_99pct_lower=lower-hw,simultaneous_99pct_upper=upper+hw))
    return dict(scalar_finite_difference_cases=len(rows),max_probability_identity_abs_error=max_algebra,
                max_margin_derivative_abs_error=max_fd,closed_image_comparisons=len(image_errors),
                max_image_abs_error=max(image_errors),max_rho_zero_abs_error=max(indep_errors),
                near_contact_exponents=wedges,joint_survival_a_0_65=bridges)

if __name__=="__main__":
    print(json.dumps(verify(),indent=2))
