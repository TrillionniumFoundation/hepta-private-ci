"""Two-regime stationary reset QVI; no long-run rate or log-chart API.

The frozen positive-gap module is unchanged and supplies only the surplus
kernel. Smooth value channels have C1 seam derivatives. Event derivatives
are explicitly unavailable near either the regime seam or state threshold.
"""
import math
import numpy as np
import stationary_reset_qvi as positive_reference

PARAMETERS=positive_reference.PARAMETERS
MACHINE_EPSILON=np.finfo(np.float64).eps
MINIMUM_RENEWAL_DENOMINATOR=1e-8
ROOT_ITERATIONS=96
ROOT_ATOL=2e-13
ROOT_RTOL=2e-13
REGIME_GUARD_FACTOR=64.
STATE_GUARD_FACTOR=64.

class DomainError(positive_reference.DomainError):
    pass

class DerivativeUnavailable(DomainError):
    pass

def _finite(values,label):
    if not all(np.isfinite(value).all() for value in values):
        raise DomainError(label+" contains a nonfinite derived quantity")

def _state(state):
    x=np.atleast_1d(np.asarray(state,dtype=float))
    if x.ndim!=1 or x.size==0 or not np.isfinite(x).all():
        raise DomainError("State must be a nonempty finite one-dimensional array")
    return x

def _scalar_surplus(y):
    if not math.isfinite(y) or y<0:
        raise DomainError("Root surplus requires finite nonnegative Y")
    if y>=1e-4:
        return math.expm1(-y)+y
    answer=0.
    for k in range(12,1,-1):
        answer=answer*y+((-1.)**k)/math.factorial(k)
    return y*y*answer

def _root(delta,q,epsilon):
    """Engineering floating bracket; no all-domain rounding proof is claimed."""
    if delta<=0:
        y=delta/epsilon
        residual=epsilon*y-delta
        return {"y":y,"iterations":0,"bracket_initial":np.array([y,y]),
                "bracket_final":np.array([y,y]),"root_residual":residual,
                "scaled_root_residual":abs(residual)/epsilon,
                "root_tolerance":ROOT_ATOL+ROOT_RTOL*abs(y),
                "method":"analytic_cycle"}
    low=delta;high=min(delta/epsilon,delta+q)
    def residual(y): return math.fsum((epsilon*y,q*_scalar_surplus(y),-delta))
    initial=np.array([low,high],dtype=float)
    if not np.isfinite(initial).all() or high<low:
        raise DomainError("Positive root bracket is not finite and ordered")
    fl,fh=residual(low),residual(high)
    allowance=32*MACHINE_EPSILON*max(abs(delta),abs(epsilon*high),abs(q*_scalar_surplus(high)))
    if fl>allowance or fh < -allowance:
        raise DomainError("Positive root endpoint signs exceed declared rounding allowance")
    iterations=0
    for _ in range(ROOT_ITERATIONS):
        midpoint=low+(high-low)/2
        if midpoint==low or midpoint==high: break
        fm=residual(midpoint);iterations+=1
        if fm==0:
            low=high=midpoint;break
        if fm<0: low=midpoint
        else: high=midpoint
    y=low+(high-low)/2
    value=residual(y);tolerance=ROOT_ATOL+ROOT_RTOL*abs(y)
    if high-low>tolerance or abs(value)/epsilon>tolerance:
        raise DomainError("Positive root failed width or scaled residual validation")
    return {"y":y,"iterations":iterations,"bracket_initial":initial,
            "bracket_final":np.array([low,high]),"root_residual":value,
            "scaled_root_residual":abs(value)/epsilon,"root_tolerance":tolerance,
            "initial_endpoint_residuals":np.array([fl,fh]),"endpoint_roundoff_allowance":allowance,
            "method":"stable_positive_bracket"}

def _geometry(parameters):
    p={name:float(parameters[name]) for name in PARAMETERS}
    if not all(math.isfinite(v) for v in p.values()):
        raise DomainError("All eight parameters must be finite")
    mu,sigma,rho,r,H,c,a,K=(p[name] for name in PARAMETERS)
    if min(sigma,rho,r,a,K)<=0:
        raise DomainError("diffusion, discount, refractory, slope and cost must be positive")
    variance=sigma*sigma
    if not math.isfinite(variance) or variance<=0:
        raise DomainError("Diffusion variance is outside the declared finite domain")
    discriminant=math.sqrt(mu*mu+2*variance*rho)
    if not math.isfinite(discriminant) or discriminant<=0:
        raise DomainError("Discriminant is outside the declared finite domain")
    lam=((mu+discriminant)/variance if mu>=0 else 2*rho/(discriminant-mu))
    q=math.exp(-rho*r);epsilon=-math.expm1(-rho*r)
    if not (math.isfinite(lam) and lam>0 and 0<q<1 and epsilon>0):
        raise DomainError("Decay and refractory discount must be finite and interior")
    h=H-c+mu/rho
    gap_term=epsilon*(1+lam*h);cost_term=lam*rho*K/a
    delta=math.fsum((gap_term,cost_term))
    regime_scale=max(1.,abs(gap_term)+abs(cost_term))
    regime_band=REGIME_GUARD_FACTOR*MACHINE_EPSILON*regime_scale
    basis=np.eye(len(PARAMETERS))
    dmu,dsigma,drho,dr,dH,dc,da,dK=basis
    dlam=(lam*dmu-sigma*lam*lam*dsigma+drho)/discriminant
    dq=-q*(r*drho+rho*dr)
    dh=dH-dc+dmu/rho-mu*drho/(rho*rho)
    ddelta=(-(1+lam*h)*dq+(epsilon*h+rho*K/a)*dlam+epsilon*lam*dh
            +(lam*K/a)*drho+(lam*rho/a)*dK-(lam*rho*K/(a*a))*da)
    _finite((lam,q,epsilon,h,delta,regime_band,dlam,dq,dh,ddelta),"Boundary geometry")
    return {"parameters":p,"lambda":lam,"q":q,"epsilon":epsilon,"h":h,
            "delta":delta,"discriminant":discriminant,"lambda_jacobian":dlam,
            "q_jacobian":dq,"delta_jacobian":ddelta,
            "regime_uncertainty_band":regime_band,
            "regime_uncertain":bool(abs(delta)<=regime_band),
            "q_plus_epsilon_minus_one":q+epsilon-1.}

def boundary(parameters):
    """Return the C1 boundary and smooth base value for both regimes.

    The event denominator Jacobian is None inside the declared regime
    uncertainty band. This is an engineering domain guard, not a proof
    of correctly rounded classification of every physical parameter tuple.
    """
    try:
        answer=_geometry(parameters)
        p=answer["parameters"]
        mu,sigma,rho,r,H,c,a,K=(p[name] for name in PARAMETERS)
        lam,q,epsilon,delta=(answer[k] for k in ("lambda","q","epsilon","delta"))
        root=_root(delta,q,epsilon);y=root["y"]
        yp=max(y,0.);exponential=math.exp(-yp);difference=-math.expm1(-yp)
        denominator=epsilon+q*difference
        if not math.isfinite(denominator) or denominator<MINIMUM_RENEWAL_DENOMINATOR:
            raise DomainError("Renewal denominator is below the declared finite domain margin")
        if y>0:
            y_delta=1/denominator;y_q=difference/denominator
        else:
            y_delta=1/epsilon;y_q=delta/(epsilon*epsilon)
        dlam=answer["lambda_jacobian"];dq=answer["q_jacobian"]
        dy=y_delta*answer["delta_jacobian"]+y_q*dq
        basis=np.eye(len(PARAMETERS));drho,dH,dc,da,dK=(basis[i] for i in (2,4,5,6,7))
        b=H-y/lam;db=dH-dy/lam+y*dlam/(lam*lam)
        prefactor=a/(rho*lam)
        if not math.isfinite(prefactor) or prefactor<=0:
            raise DomainError("Surplus prefactor must be finite and positive")
        dprefactor=prefactor*(da/a-drho/rho-dlam/lam)
        Fy=_scalar_surplus(yp)
        base_value=math.fsum((q*prefactor*Fy,-K))/epsilon
        dFy=difference*dy if y>0 else np.zeros(len(PARAMETERS))
        dnumerator=dq*prefactor*Fy+q*dprefactor*Fy+q*prefactor*dFy-dK
        dbase=(dnumerator+base_value*dq)/epsilon
        linear_value=(a/rho)*(b-c+mu/rho+1/lam)
        ddenominator=None
        if not answer["regime_uncertain"]:
            ddenominator=(-exponential*dq+q*exponential*dy if y>0 else -dq)
        answer.update(root)
        answer.update({"branch":"positive_gap" if delta>0 else "immediate_cycle",
            "chi":delta+q,"chi_jacobian":answer["delta_jacobian"]+dq,
            "regime_margin":delta,"boundary":b,"reset_gap":y/lam,
            "y_partial_delta":y_delta,"y_partial_q_at_fixed_delta":y_q,
            "y_jacobian":dy,"boundary_jacobian":db,
            "renewal_denominator":denominator,"denominator_jacobian":ddenominator,
            "denominator_jacobian_available":ddenominator is not None,
            "prefactor":prefactor,"prefactor_jacobian":dprefactor,
            "value_at_boundary":base_value,"value_at_boundary_jacobian":dbase,
            "linear_intercept_diagnostic":linear_value,
            "intercept_identity_difference":base_value-linear_value,
            "scaled_root_intercept_prediction":prefactor*root["root_residual"]/epsilon})
        numeric=[v for k,v in answer.items() if k not in ("parameters","branch","method") and v is not None]
        _finite(numeric,"Boundary outputs")
        return answer
    except DomainError:
        raise
    except (OverflowError,ZeroDivisionError,ValueError) as error:
        raise DomainError("Boundary arithmetic is outside the declared finite domain: "+str(error)) from error

def evaluate(state,boundary_state):
    """Raw U, Call surplus and smooth risk, with fixed-state eight-parameter J.

    Raw outputs include action states. This function does not extend the
    strictly active logC/logitP or inverse APIs to nonfinite log coordinates.
    """
    x=_state(state);q=boundary_state;p=q["parameters"]
    lam=q["lambda"];margin=x-q["boundary"];active=margin>0
    sp=np.maximum(margin,0.);z=lam*sp
    _finite((margin,z),"State coordinates")
    exponential=np.exp(-z);difference=-np.expm1(-z)
    F=positive_reference._surplus_kernel(z)
    C=q["prefactor"]*F;P=(1+z)*exponential
    dz=sp[:,None]*q["lambda_jacobian"]-lam*active[:,None]*q["boundary_jacobian"]
    dC=F[:,None]*q["prefactor_jacobian"]+q["prefactor"]*difference[:,None]*dz
    dP=-z[:,None]*exponential[:,None]*dz
    U=q["value_at_boundary"]+C;dU=q["value_at_boundary_jacobian"][None,:]+dC
    Cx=(p["reward_slope"]/p["discount"])*difference
    Px=-lam*z*exponential
    answer={"state":x,"margin":margin,"active":active,"z":z,
        "surplus":C,"smooth_risk":P,"value":U,
        "surplus_parameter_jacobian":dC,"risk_parameter_jacobian":dP,
        "value_parameter_jacobian":dU,"surplus_state_derivative":Cx,
        "risk_state_derivative":Px,"value_state_derivative":Cx,
        "value_at_boundary":q["value_at_boundary"],
        "value_at_boundary_jacobian":q["value_at_boundary_jacobian"]}
    _finite(answer.values(),"Smooth outputs")
    return answer

def event_forward(state,boundary_state):
    """All-state exact discounted event values, including immediate actions."""
    x=_state(state);q=boundary_state
    margin=x-q["boundary"];active=margin>0;sp=np.maximum(margin,0.)
    z=q["lambda"]*sp
    _finite((margin,z),"Event coordinates")
    transform=np.exp(-z);count=transform/q["renewal_denominator"]
    state_scale=np.maximum.reduce((np.ones_like(x),np.abs(x),
        np.full_like(x,abs(q["boundary"])),np.full_like(x,1/q["lambda"])))
    state_band=STATE_GUARD_FACTOR*MACHINE_EPSILON*state_scale
    answer={"state":x,"margin":margin,"active":active,"z":z,
        "discounted_first_event":transform,"discounted_count":count,
        "renewal_denominator":q["renewal_denominator"],
        "regime_uncertain":q["regime_uncertain"],
        "state_uncertainty_band":state_band,
        "state_uncertain":np.abs(margin)<=state_band}
    _finite(answer.values(),"Event values")
    return answer

def event_jacobian(state,boundary_state):
    """Event J away from both seams; strictly inactive states are allowed.

    Regime rejection takes priority at the intersection. event_forward
    still supplies continuous values there; no placeholder J is returned.
    """
    q=boundary_state;values=event_forward(state,q)
    if q["regime_uncertain"] or q["denominator_jacobian"] is None:
        raise DerivativeUnavailable("regime_seam_uncertainty")
    if np.any(values["state_uncertain"]):
        raise DerivativeUnavailable("state_threshold_uncertainty")
    active=values["active"];sp=np.maximum(values["margin"],0.)
    dz=sp[:,None]*q["lambda_jacobian"]-q["lambda"]*active[:,None]*q["boundary_jacobian"]
    R=values["discounted_first_event"];N=values["discounted_count"]
    dR=-R[:,None]*dz
    dN=N[:,None]*(-dz-q["denominator_jacobian"][None,:]/q["renewal_denominator"])
    Rx=-q["lambda"]*R*active;Nx=Rx/q["renewal_denominator"]
    answer={**values,"first_event_parameter_jacobian":dR,"count_parameter_jacobian":dN,
            "first_event_state_derivative":Rx,"count_state_derivative":Nx}
    _finite(answer.values(),"Event derivatives")
    return answer

def diagnostics(state,boundary_state):
    """Actual QVI residuals with the action-side generator at x=b."""
    x=_state(state);q=boundary_state;p=q["parameters"]
    output=evaluate(x,q)
    reset_value=evaluate([p["reset_level"]],q)["value"][0]
    obstacle=-p["event_cost"]+q["q"]*reset_value
    curvature=np.where(output["active"],
        (p["reward_slope"]/p["discount"])*q["lambda"]*np.exp(-output["z"]),0.)
    generator=(p["drift"]*output["surplus_state_derivative"]
        +.5*p["diffusion"]**2*curvature-p["discount"]*output["value"]
        +p["reward_slope"]*(x-p["reward_center"]))
    obstacle_residual=obstacle-output["value"]
    answer={"generator_residual":generator,"obstacle_residual":obstacle_residual,
        "qvi_residual":np.maximum(generator,obstacle_residual),
        "value_matching_residual":q["value_at_boundary"]-obstacle,
        "reset_value":reset_value,"obstacle":obstacle,
        "action_generator_at_boundary":-p["discount"]*q["value_at_boundary"]
             +p["reward_slope"]*(q["boundary"]-p["reward_center"]),
        "ideal_action_generator_limit":-p["reward_slope"]*p["diffusion"]**2*q["lambda"]/(2*p["discount"]),
        "continuation_curvature_right_at_boundary":p["reward_slope"]*q["lambda"]/p["discount"]}
    _finite(answer.values(),"QVI diagnostics")
    return answer
