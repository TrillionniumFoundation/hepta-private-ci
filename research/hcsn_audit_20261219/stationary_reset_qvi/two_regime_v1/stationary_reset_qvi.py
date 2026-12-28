"""Stationary Brownian reset QVI with an endogenous Lambert-W boundary.

This module implements only the strictly positive reset-gap regime. Its smooth
risk readout is distinct from the exact discounted first-passage transform.
"""
import math
import numpy as np
from scipy.special import lambertw

PARAMETERS=("drift","diffusion","discount","refractory","reset_level",
            "reward_center","reward_slope","event_cost")
MINIMUM_RENEWAL_DENOMINATOR=1e-8
MINIMUM_DIMENSIONLESS_GAP=1e-10

class DomainError(ValueError):
    pass

def boundary(parameters):
    p={name:float(parameters[name]) for name in PARAMETERS}
    if not all(math.isfinite(v) for v in p.values()):
        raise DomainError("All parameters must be finite")
    mu,sigma,rho,r,H,c,a,K=(p[name] for name in PARAMETERS)
    if min(sigma,rho,r,a,K)<=0:
        raise DomainError("diffusion, discount, refractory, reward_slope and event_cost must be positive")
    variance=sigma*sigma
    if not math.isfinite(variance) or variance<=0:
        raise DomainError("Derived diffusion variance must be finite and positive")
    discriminant=math.sqrt(mu*mu+2*variance*rho)
    if not math.isfinite(discriminant) or discriminant<=0:
        raise DomainError("Derived discriminant must be finite and positive")
    lam=((mu+discriminant)/variance if mu>=0
         else 2*rho/(discriminant-mu))
    if not math.isfinite(lam) or lam<=0:
        raise DomainError("Derived decay rate must be finite and positive")
    q=math.exp(-rho*r)
    one_minus_q=-math.expm1(-rho*r)
    if not 0<q<1:
        raise DomainError("Refractory discount not strictly interior in floating point")
    hbar=H-c+mu/rho
    zeta=one_minus_q*hbar+rho*K/a
    chi=1+lam*zeta
    # chi-q is evaluated directly to avoid subtracting near-unit numbers.
    regime_margin=one_minus_q*(1+lam*hbar)+lam*rho*K/a
    if regime_margin<=0:
        raise DomainError("No strictly positive reset gap: immediate-cycle regime")
    if not all(math.isfinite(v) for v in (lam,chi,regime_margin)):
        raise DomainError("Derived boundary quantities are nonfinite")
    argument=-q*math.exp(-chi)
    principal=complex(lambertw(argument,k=0,tol=1e-13))
    if not math.isfinite(principal.real) or abs(principal.imag)>1e-12:
        raise DomainError("Principal Lambert-W evaluation is not finite and real")
    y=chi+principal.real
    denominator=-math.expm1(-rho*r-y)
    if y<MINIMUM_DIMENSIONLESS_GAP or denominator<MINIMUM_RENEWAL_DENOMINATOR:
        raise DomainError("Numerical gap or renewal denominator is below the frozen domain margin")
    b=H-y/lam
    differential=np.eye(len(PARAMETERS))
    dmu,dsigma,drho,dr,dH,dc,da,dK=differential
    dlam=(lam*dmu+drho-sigma*lam*lam*dsigma)/discriminant
    dq=-q*(r*drho+rho*dr)
    dhbar=dH-dc+dmu/rho-mu*drho/(rho*rho)
    dzeta=(-dq*hbar+one_minus_q*dhbar+(K/a)*drho
           +(rho/a)*dK-(rho*K/(a*a))*da)
    dchi=dlam*zeta+lam*dzeta
    dy=(dchi-math.exp(-y)*dq)/denominator
    db=dH-dy/lam+y*dlam/(lam*lam)
    ddenominator=-math.exp(-y)*dq+q*math.exp(-y)*dy
    answer={"parameters":p,"lambda":lam,"q":q,"chi":chi,"y":y,"boundary":b,
            "reset_gap":y/lam,"renewal_denominator":denominator,
            "regime_margin":regime_margin,"lambert_argument":argument,
            "lambert_w0":principal.real,"discriminant":discriminant,
            "root_residual":y+q*math.exp(-y)-chi,
            "lambda_jacobian":dlam,"q_jacobian":dq,"chi_jacobian":dchi,
            "y_jacobian":dy,"boundary_jacobian":db,
            "denominator_jacobian":ddenominator}
    if not all(np.isfinite(v).all() for n,v in answer.items() if n!="parameters"):
        raise DomainError("Derived boundary or parameter Jacobians are nonfinite")
    return answer

def _surplus_kernel(z):
    """exp(-z)-1+z, with a Taylor expansion in the cancellation region."""
    z=np.asarray(z,dtype=float)
    answer=np.expm1(-z)+z
    small=abs(z)<1e-4
    if np.any(small):
        t=z[small]
        # Terms k=2,...,10. This is solely a stable evaluation of the same function.
        series=np.zeros_like(t)
        for k in range(10,1,-1):
            series=series*t+((-1.)**k)/math.factorial(k)
        answer[small]=t*t*series
    return answer

def evaluate(state,boundary_state):
    """Smooth value surplus/risk and their exact interior parameter Jacobians.

    State is held fixed when differentiating parameters. Exact discounted event
    transforms have their own strictly-active-domain first_passage API.
    """
    x=np.atleast_1d(np.asarray(state,dtype=float))
    if x.ndim!=1 or not np.isfinite(x).all():
        raise DomainError("State must be a finite one-dimensional array")
    q=boundary_state
    p=q["parameters"]
    a,rho,sigma=p["reward_slope"],p["discount"],p["diffusion"]
    b,lam=q["boundary"],q["lambda"]
    s=x-b
    active=s>0
    sp=np.maximum(s,0.)
    z=lam*sp
    exponential=np.exp(-z)
    prefactor=a/(rho*lam)
    surplus=prefactor*_surplus_kernel(z)
    smooth_risk=(1+z)*exponential
    difference=-np.expm1(-z)
    dz=sp[:,None]*q["lambda_jacobian"]-lam*q["boundary_jacobian"][None,:]
    dz[~active]=0.
    basis=np.eye(len(PARAMETERS))
    dlogprefactor=(basis[6]/a-basis[2]/rho-q["lambda_jacobian"]/lam)
    surplus_jac=surplus[:,None]*dlogprefactor+prefactor*difference[:,None]*dz
    smooth_risk_jac=-z[:,None]*exponential[:,None]*dz
    surplus_state_derivative=(a/rho)*difference
    risk_state_derivative=-lam*z*exponential
    # C1 obstacle extension; both derivatives vanish at and below the boundary.
    surplus_jac[~active]=0.
    smooth_risk_jac[~active]=0.
    intercept=b-p["reward_center"]+sigma*sigma*lam/(2*rho)
    value_at_boundary=(a/rho)*intercept
    dintercept=(q["boundary_jacobian"]-basis[5]
       +(sigma*lam/rho)*basis[1]+sigma*sigma*q["lambda_jacobian"]/(2*rho)
       -sigma*sigma*lam*basis[2]/(2*rho*rho))
    intercept_jac=(a/rho)*dintercept+value_at_boundary*(basis[6]/a-basis[2]/rho)
    value=value_at_boundary+surplus
    value_jac=intercept_jac[None,:]+surplus_jac
    answer={"state":x,"margin":s,"active":active,"surplus":surplus,
            "smooth_risk":smooth_risk,"value":value,
            "surplus_parameter_jacobian":surplus_jac,
            "risk_parameter_jacobian":smooth_risk_jac,
            "value_parameter_jacobian":value_jac,
            "surplus_state_derivative":surplus_state_derivative,
            "risk_state_derivative":risk_state_derivative,
            "value_at_boundary":value_at_boundary,
            "value_at_boundary_jacobian":intercept_jac}
    if not all(np.isfinite(v).all() for v in answer.values()):
        raise DomainError("Derived smooth outputs are nonfinite")
    return answer

def first_passage(state,boundary_state):
    """Discounted event transform and count, only for strictly active states."""
    x=np.atleast_1d(np.asarray(state,dtype=float))
    q=boundary_state
    if x.ndim!=1 or not np.isfinite(x).all() or np.any(x<=q["boundary"]):
        raise DomainError("Exact event derivatives require states strictly above the boundary")
    s=x-q["boundary"]
    z=q["lambda"]*s
    transform=np.exp(-z)
    count=transform/q["renewal_denominator"]
    dz=s[:,None]*q["lambda_jacobian"]-q["lambda"]*q["boundary_jacobian"][None,:]
    answer={"state":x,"discounted_first_event":transform,"discounted_count":count,
            "first_event_parameter_jacobian":-transform[:,None]*dz,
            "count_parameter_jacobian":count[:,None]*(
                -dz-q["denominator_jacobian"]/q["renewal_denominator"])}
    if not all(np.isfinite(v).all() for v in answer.values()):
        raise DomainError("Derived exact event outputs are nonfinite")
    return answer


def diagnostics(state,boundary_state):
    """Algebraic QVI residuals, with the action-side generator at x=b.

    The value is only C1 at the boundary; no two-sided second derivative is claimed.
    """
    x=np.atleast_1d(np.asarray(state,dtype=float))
    q=boundary_state;p=q["parameters"]
    output=evaluate(x,q)
    H=evaluate([p["reset_level"]],q)["value"][0]
    obstacle=-p["event_cost"]+q["q"]*H
    active=output["active"]
    second=np.where(active,(p["reward_slope"]/p["discount"])*q["lambda"]*
                    np.exp(-q["lambda"]*np.maximum(output["margin"],0.)),0.)
    generator=(p["drift"]*output["surplus_state_derivative"]
          +.5*p["diffusion"]**2*second-p["discount"]*output["value"]
          +p["reward_slope"]*(x-p["reward_center"]))
    obstacle_residual=obstacle-output["value"]
    return {"generator_residual":generator,"obstacle_residual":obstacle_residual,
            "qvi_residual":np.maximum(generator,obstacle_residual),
            "value_matching_residual":output["value_at_boundary"]-obstacle,
            "smooth_pasting_right_derivative":0.,
            "continuation_curvature_right_at_boundary":
                 p["reward_slope"]*q["lambda"]/p["discount"],
            "action_generator_limit":
                 -p["reward_slope"]*p["diffusion"]**2*q["lambda"]/(2*p["discount"])}
