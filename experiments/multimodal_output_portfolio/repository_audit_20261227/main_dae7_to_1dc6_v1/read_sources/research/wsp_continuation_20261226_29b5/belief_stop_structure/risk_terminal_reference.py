"""Exact terminal utility for one shared, precommitted CVaR threshold.

This is an arithmetic reference, not a deployed policy or a calibrated posterior.
"""
from fractions import Fraction as F


def positive(x):
    return max(x,F())


def terminal_scores(p,c,eta,lam=F(1,4),alpha=F(1,20)):
    if not all(type(x) is F for x in (p,c,eta,lam,alpha)):
        raise TypeError('Exact Fraction inputs required')
    if not (0<=p<=1 and c>=0 and lam>=0 and 0<alpha<=1):
        raise ValueError('Terminal utility domain')
    k=lam/alpha
    a,b,z=positive(c+1-eta),positive(c-1-eta),positive(c-eta)
    m=-k*(a+b-2*z)/2
    d=(2*p-1)*(1+k*(a-b)/2)
    stop=-c-k*z
    submit0=1-2*p-c-k*(p*a+(1-p)*b)
    submit1=2*p-1-c-k*((1-p)*a+p*b)
    return {'stop':stop,'submit0':submit0,'submit1':submit1,
            'relative_stop':F(),'relative_submit0':m-d,'relative_submit1':m+d,
            'common_offset':m,'signed_component':d,'A':a,'B':b,'C':z}


def interval_relative_scores(lower,upper,c,eta,lam=F(1,4),alpha=F(1,20)):
    if not (type(lower) is F and type(upper) is F and 0<=lower<=upper<=1):
        raise ValueError('Exact ordered probability interval required')
    lo=terminal_scores(lower,c,eta,lam,alpha)
    hi=terminal_scores(upper,c,eta,lam,alpha)
    return {'stop':F(),'submit0':hi['relative_submit0'],
            'submit1':lo['relative_submit1']}
