"""Positive finite-law entropic example, not a full-Gaussian integrator."""
from fractions import Fraction as F
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
from robust_kl import log_interval

def exact_loss_law(weights,exponential_losses,tau):
    if type(weights) is not tuple or type(exponential_losses) is not tuple or not 1<=len(weights)<=8 or len(weights)!=len(exponential_losses):
        raise ValueError('Fixed finite-law dimension')
    if any(type(x) is not F for x in (*weights,*exponential_losses,tau)):
        raise TypeError('Explicit exact Fraction inputs')
    if min(weights)<0 or sum(weights)!=1 or min(exponential_losses)<=0 or tau<=0:
        raise ValueError('Normalized nonnegative law and positive losses/temperature')
    if any(max(abs(x.numerator).bit_length(),x.denominator.bit_length())>64 for x in (*weights,*exponential_losses,tau)):
        raise ValueError('Fixed small-example input-bit bound')
    z=sum(p*a for p,a in zip(weights,exponential_losses));tilt=tuple(p*a/z for p,a in zip(weights,exponential_losses))
    lower,upper=log_interval(z)
    return {'moment':z,'tilt':tilt,'value_interval':(-tau*upper,-tau*lower),
            'function_variation_weights':tilt,'is_full_Gaussian_integration':False,
            'interpretation':'Caller supplies exact positive exp(-u/tau) values'}

def gibbs_gap(candidate,tilted,tau):
    if len(candidate)!=len(tilted) or any(type(x) is not F for x in (*candidate,*tilted,tau)):
        raise TypeError('Same exact finite domain')
    if min(candidate)<0 or min(tilted)<0 or sum(candidate)!=1 or sum(tilted)!=1 or tau<=0:
        raise ValueError('Two probability laws and positive temperature')
    lo=hi=F()
    for q,p in zip(candidate,tilted):
        if not q:continue
        if p==0:raise ValueError('Absolute continuity for finite KL')
        a,b=log_interval(q/p);lo+=tau*q*a;hi+=tau*q*b
    return lo,hi

def price_assembly(tilted_hessian,tilted_gradient_outer,h,tau,factor):
    """Caller-certified tilted moments only; no integration provenance inferred."""
    from exact_gaussian import multiply,scale
    for matrix in (tilted_hessian,tilted_gradient_outer):
        if type(matrix) is not tuple or len(matrix)!=2 or any(type(row) is not tuple or len(row)!=2 for row in matrix):
            raise ValueError('Exact2x2 tilted moments')
        if any(type(x) is not F for row in matrix for x in row):raise TypeError('Exact moments')
        if matrix[0][1]!=matrix[1][0]:raise ValueError('Symmetric tilted moments')
    if (type(factor) is not tuple or len(factor)!=2 or any(type(row) is not tuple for row in factor)
            or not 1<=len(factor[0])<=2 or len(factor[1])!=len(factor[0])
            or any(type(x) is not F for row in factor for x in row)
            or type(h) is not F or type(tau) is not F or h<=0 or tau<=0):
        raise ValueError('Exact factor, positive step and temperature')
    kernel=tuple(tuple(a-b/tau for a,b in zip(x,y)) for x,y in zip(tilted_hessian,tilted_gradient_outer))
    return {'relative_covariance_gradient':scale(kernel,h/2),
            'two_sided_factor_gradient':scale(multiply(kernel,factor),h),
            'caller_integrals_authenticated_here':False,
            'fixed_empirical_function_gradient_claimed':False}
