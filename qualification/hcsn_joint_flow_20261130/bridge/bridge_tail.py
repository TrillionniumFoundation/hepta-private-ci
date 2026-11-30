"""Two-cell first-hit reference using images and one-dimensional quadrature.

Computes log P(hit) without forming 1-P(survive), for positive normalized
endpoint margins. Status flags concern numerical accuracy only.
"""
import math
import warnings

import numpy as np
from scipy.integrate import IntegrationWarning, quad


def log_hit(left, right, rho, tol=2e-10):
    a,b=tuple(left),tuple(right)
    if len(a)!=2 or len(b)!=2 or not all(math.isfinite(v) for v in (*a,*b,rho)):
        raise ValueError("Require two finite margins at each end and finite correlation")
    if not -1 < rho < 1 or min(*a,*b) <= 0:
        raise ValueError("Reference uses interior positive endpoints and nonsingular correlation")
    alpha=math.acos(-rho)
    h=math.pi/alpha
    if h>4096:
        raise ValueError("Image-count limit exceeded near singular anticorrelation")
    root=math.sqrt((1-rho)*(1+rho))
    def polar(x):
        u=(x[0]-rho*x[1])/root
        return math.hypot(u,x[1]),math.atan2(x[1],u)
    r,theta=polar(a)
    s,phi=polar(b)
    z=r*s
    delta=theta-phi
    sigma=theta+phi
    log_single=(-2*a[0]*b[0],-2*a[1]*b[1])
    scale=max(log_single)
    gauss_log=-2*z*math.cos(delta/2)**2
    def image(beta, k):
        angle=beta+2*k*alpha
        at_edge=abs(abs(angle)-math.pi) <= 8*np.finfo(float).eps*math.pi
        if abs(angle)>math.pi and not at_edge:
            return 0.
        if beta==sigma and k in (-1,0):
            exponent=log_single[0 if k==-1 else 1]
        else:
            exponent=-2*z*math.sin((angle+delta)/2)*math.sin((angle-delta)/2)
        val=math.exp(exponent-scale)
        return val/2 if at_edge else val
    pieces=[]
    for beta,sign in [(delta,-1),(sigma,1)]:
        first=math.floor((-math.pi-beta)/(2*alpha))-1
        last=math.ceil((math.pi-beta)/(2*alpha))+1
        for k in range(first,last+1):
            if beta==delta and k==0:
                continue
            pieces.append(sign*image(beta,k))
    # Integral of each absolute angular kernel is <= pi/h.
    scale_gaussian=math.exp(gauss_log-scale)
    error=2*scale_gaussian
    method="bounded_images"
    if error>tol/30:
        method="images_and_quadrature"
        error=0.
        for beta,sign in [(delta,1),(sigma,-1)]:
            for angle in (h*(math.pi+beta),h*(math.pi-beta)):
                v=math.remainder(angle,2*math.pi)
                if abs(v)<1.4e-14 or abs(abs(v)-math.pi)<1.4e-14:
                    continue
                sn=abs(math.sin(v))
                cs=math.cos(v)
                # y0,y1 span the Cauchy quantile interval; mapping removes
                # the angular kernel pole close to an image cutoff.
                y0=math.atan2(-cs,sn)
                y1=abs(v)/2
                def integrand(y):
                    u=cs+sn*math.tan(y)
                    if u<=0:
                        return 0.
                    t=-math.log(min(u,1.))/h
                    if t>700:
                        return 0.
                    return math.exp(-2*z*math.sinh(t/2)**2)
                with warnings.catch_warnings():
                    warnings.simplefilter('error',IntegrationWarning)
                    try:
                        area,err=quad(integrand,y0,y1,epsabs=2e-13,epsrel=2e-13,limit=200)
                    except IntegrationWarning as exc:
                        raise ArithmeticError("Angular quadrature did not converge") from exc
                coef=sign*math.copysign(1,v)*scale_gaussian/math.pi
                pieces.append(coef*area)
                error+=abs(coef*err)
    q=math.fsum(pieces)
    numerical=error+64*np.finfo(float).eps*sum(map(abs,pieces))
    if not 1-tol <= q <= sum(math.exp(v-scale) for v in log_single)+tol:
        raise ArithmeticError("Result violates exact marginal bounds")
    if numerical>tol or q<=0:
        raise ArithmeticError("Requested relative tolerance could not be resolved")
    return dict(log_hit=scale+math.log(q), estimate_relative_error=numerical/q,
                method=method, z=z, h=h)


def sensitivity(left,right,rho):
    """Five-point numerical derivative of log P(hit) using relative coordinates.

    Returns gradients in log-margin and Fisher correlation coordinates, together
    with an explicit flag for directions unresolved against refinement/noise.
    """
    x=np.r_[np.log(left),np.log(right),np.arctanh(rho)]
    def fun(v):
        result=log_hit(np.exp(v[:2]),np.exp(v[2:4]),float(np.tanh(v[4])))
        return result['log_hit'], result['estimate_relative_error']
    results=[]
    for d in np.eye(5):
        def stencil(h):
            values=[fun(x+k*h*d) for k in (-2,-1,1,2)]
            coefficients=np.array([1.,-8.,8.,-1.])/(12*h)
            val=math.fsum(float(c*v[0]) for c,v in zip(coefficients,values))
            err=sum(abs(c)*(v[1]+np.finfo(float).eps*(1+abs(v[0])))
                    for c,v in zip(coefficients,values))
            return val,err
        rough,err1=stencil(5e-4)
        fine,err2=stencil(2.5e-4)
        uncertainty=abs(rough-fine)+max(err1,err2)
        if uncertainty>1e-8*max(1,abs(fine)) and abs(rough-fine)>4*max(err1,err2):
            for step in (1.25e-4,6.25e-5):
                candidate,err3=stencil(step)
                new_uncertainty=abs(candidate-fine)+max(err2,err3)
                if new_uncertainty >= uncertainty:
                    break
                uncertainty=new_uncertainty
                fine,err2=candidate,err3
        resolved=abs(fine)>8*uncertainty
        results.append(dict(value=fine,refinement_error=uncertainty,
                            resolved=bool(resolved)))
    return results


def log_hit_enclosure(left, right, rho, target=1e-9):
    """Outward-rounded value bounds, independent of the angular quadrature.

    Inputs denote their stored binary64 values. Combines marginal, correlation,
    and image-plus-absolute-integral bounds. Width is in log-probability units.
    """
    import mpmath as mp
    iv=mp.iv
    previous=iv.dps
    try:
        iv.dps=45
        # Classify invalid inputs before doing expensive interval arithmetic.
        a,b=tuple(map(float,left)),tuple(map(float,right))
        rho=float(rho)
        if len(a)!=2 or len(b)!=2 or not all(math.isfinite(x) and x>0 for x in (*a,*b)):
            raise ValueError("Expected positive finite endpoint margins")
        if not -1<rho<1 or math.pi/math.acos(-rho)>4096:
            raise ValueError("Correlation outside the reference image budget")
        c=iv.mpf(rho)
        a,b=list(map(iv.mpf,a)),list(map(iv.mpf,b))
        root=iv.sqrt(1-c*c)
        alpha=iv.atan2(root,-c)
        h=iv.pi/alpha
        def polar(v):
            x=(v[0]-c*v[1])/root
            return iv.sqrt(x*x+v[1]*v[1]),iv.atan2(v[1],x)
        r,t=polar(a); s,u=polar(b)
        z=r*s
        delta=t-u
        single=[iv.exp(-2*x*y) for x,y in zip(a,b)]
        lower=max(p.a for p in single)
        upper=min(iv.mpf(1).b,(single[0]+single[1]).b)
        independent=single[0]+single[1]-single[0]*single[1]
        if rho<=0:
            lower=max(lower,independent.a)
        if rho>=0:
            upper=min(upper,independent.b)
        total=iv.mpf(0)
        for is_rotation,beta in [(True,delta),(False,t+u)]:
            first=math.floor(float(((-iv.pi-beta)/(2*alpha)).a))-2
            last=math.ceil(float(((iv.pi-beta)/(2*alpha)).b))+2
            for k in range(first,last+1):
                if is_rotation and k==0:
                    continue
                gamma=beta+2*k*alpha
                if abs(gamma).a>iv.pi.b:
                    continue
                if not is_rotation and k in (-1,0):
                    weight=single[0 if k==-1 else 1]
                else:
                    exponent=-2*z*iv.sin((gamma+delta)/2)*iv.sin((gamma-delta)/2)
                    weight=iv.exp(exponent)
                if abs(gamma).b>=iv.pi.a:
                    weight*=iv.mpf([0,1])
                total+=(-weight if is_rotation else weight)
        remainder=2*iv.exp(-2*z*iv.cos(delta/2)**2)
        lower=max(lower,(total-remainder).a)
        upper=min(upper,(total+remainder).b)
        if lower>upper:
            raise ArithmeticError("Inconsistent probability bounds")
        # Widen by one binary64 step on conversion of the log interval.
        lo=np.nextafter(float(iv.log(lower).a),-np.inf)
        hi=np.nextafter(float(iv.log(upper).b),np.inf)
        return dict(low_log=float(lo),high_log=float(hi),
                    resolved=bool(hi-lo<=target),target=target)
    finally:
        iv.dps=previous
