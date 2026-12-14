"""Independent killed-resolvent integration followed by true-hit renewal.

No import of model.py. Source amplitude is an explicit input contract. The
post-hit renewal denominator uses the hitting transform, never psi(a).
"""
import math
from scipy.integrate import quad


def hit_transform(y,drift,sigma,discount):
    if y<=0:return 1.,0.
    # t=(y/sigma)^2*s makes the first-passage peak numerically resolvable.
    time_scale=(y/sigma)**2
    drift_scale=drift*y/sigma**2
    def density(s):
        if s<=0:return 0.
        exponent=-.5*(1+drift_scale*s)**2/s-discount*time_scale*s
        return math.exp(exponent)/(math.sqrt(2*math.pi)*s**1.5)
    return quad(density,0.,math.inf,epsabs=2e-12,epsrel=2e-12,limit=200)


def running_potential(y,drift,sigma,discount,amplitude,kappa):
    if y<=0:return 0.,0.
    root=math.sqrt(drift*drift+2*discount*sigma*sigma)
    alpha=root/(sigma*sigma); beta=drift/(sigma*sigma)
    def integrand(z):
        exponent=beta*(z-y)-alpha*abs(z-y)
        green=math.exp(exponent)*(-math.expm1(-2*alpha*min(y,z)))/root
        reward=amplitude*(discount+sigma*sigma*kappa*kappa)*math.exp(-2*kappa*z)
        return green*reward
    lower,err1=quad(integrand,0.,y,epsabs=2e-11,epsrel=2e-12,limit=150)
    upper,err2=quad(integrand,y,math.inf,epsabs=2e-11,epsrel=2e-12,limit=150)
    return lower+upper,err1+err2


def linear_reward_potential(y,drift,sigma,discount,boundary,slope):
    if y<=0:return 0.,0.
    root=math.sqrt(drift*drift+2*discount*sigma*sigma)
    alpha=root/(sigma*sigma);beta=drift/(sigma*sigma)
    def integrand(z):
        green=math.exp(beta*(z-y)-alpha*abs(z-y))*(-math.expm1(-2*alpha*min(y,z)))/root
        return green*slope*(boundary+z)
    lower,err1=quad(integrand,0.,y,epsabs=2e-11,epsrel=2e-12,limit=150)
    upper,err2=quad(integrand,y,math.inf,epsabs=2e-11,epsrel=2e-12,limit=150)
    return lower+upper,err1+err2


def renewal_value(state,drift,sigma,discount,boundary,reset,delay,amplitude,kappa):
    y=max(state-boundary,0.); gap=max(reset-boundary,0.)
    hit,hit_error=hit_transform(y,drift,sigma,discount)
    reset_hit,reset_hit_error=hit_transform(gap,drift,sigma,discount)
    potential,potential_error=running_potential(y,drift,sigma,discount,amplitude,kappa)
    reset_potential,reset_potential_error=running_potential(gap,drift,sigma,discount,amplitude,kappa)
    delta=math.exp(-discount*delay)
    denominator=1-delta*reset_hit
    if denominator<=0:raise ValueError('True renewal is unresolved')
    reset_value=(reset_potential+reset_hit)/denominator
    value=potential+hit*(1+delta*reset_value)
    return {'value':value,'reset_value':reset_value,'hit':hit,'reset_hit':reset_hit,
            'running_potential':potential,'reset_running_potential':reset_potential,
            'true_renewal_denominator':denominator,
            'quadrature_absolute_error_estimates':[hit_error,reset_hit_error,potential_error,reset_potential_error]}


def global_objective_value(state,drift,sigma,discount,boundary,reset,delay,
                           amplitude,kappa,reward_slope,reset_cost,risk_penalty):
    """Actual renewal evaluation of qX-lambda*g_R and event cost c+lambda."""
    risk=renewal_value(state,drift,sigma,discount,boundary,reset,delay,amplitude,kappa)
    linear_x,err_x=linear_reward_potential(max(state-boundary,0.),drift,sigma,discount,boundary,reward_slope)
    linear_a,err_a=linear_reward_potential(max(reset-boundary,0.),drift,sigma,discount,boundary,reward_slope)
    source_x=linear_x-risk_penalty*risk['running_potential']
    source_a=linear_a-risk_penalty*risk['reset_running_potential']
    cost=reset_cost+risk_penalty
    delta=math.exp(-discount*delay)
    at_reset=(source_a-cost*risk['reset_hit'])/risk['true_renewal_denominator']
    result=source_x+risk['hit']*(-cost+delta*at_reset)
    return {'value':result,'reset_value':at_reset,
            'linear_source_integral_errors':[err_x,err_a],**{'risk_'+k:v for k,v in risk.items()}}
