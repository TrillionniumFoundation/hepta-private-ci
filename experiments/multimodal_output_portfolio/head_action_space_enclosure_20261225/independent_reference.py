"""Fixed qualification references using direct exact sums, not the production recurrence."""
from fractions import Fraction as Q
from math import factorial

N = 96
COUNTS = {"exp_requests":0,"exp_terms":0,"log_requests":0,"unit_log_requests":0,
          "log_terms":0,"known_moment_requests":0,"coordinate_squared_terms":0}


def exponential(z):
    COUNTS["exp_requests"] += 1
    if abs(z) > 8:
        raise ValueError("Reference exponential domain")
    if z == 0:
        return Q(1),Q(1)
    if 0 < abs(z) < Q(1,1<<128):
        x = abs(z)
        lo,hi = 1+x,1/(1-x)
    else:
        x = abs(z)
        COUNTS["exp_terms"] += N+1
        terms = [x**k/Q(factorial(k)) for k in range(N+1)]
        lo = sum(terms,Q())
        hi = lo+x**(N+1)/Q(factorial(N+1))/(1-x/Q(N+2))
    return (1/hi,1/lo) if z<0 else (lo,hi)


def unit_log(x):
    COUNTS["unit_log_requests"] += 1
    COUNTS["log_terms"] += N
    y = (x-1)/(x+1)
    terms = [2*y**(2*k+1)/Q(2*k+1) for k in range(N)]
    lo = sum(terms,Q())
    hi = lo+2*y**(2*N+1)/Q(2*N+1)/(1-y*y)
    return lo,hi


def logarithm(x):
    COUNTS["log_requests"] += 1
    if x <= 0:
        raise ValueError("Reference positive logarithm")
    eps = x-1
    if 0 < eps < Q(1,1<<128):
        return eps-eps*eps/2,eps
    if -Q(1,1<<128) < eps < 0:
        a = -eps
        return -a/(1-a),-a
    k = 0
    while x<1:
        x *= 2; k -= 1
    while x>=2:
        x /= 2; k += 1
    a,b = unit_log(x);c,d = unit_log(Q(2))
    return a+min(k*c,k*d),b+max(k*c,k*d)


def known_moment(problem, token, image):
    COUNTS["known_moment_requests"] += 1
    lo = hi = Q()
    for beta,label,target,c in zip(problem.beta,problem.labels,problem.images,problem.visible_errors):
        COUNTS["coordinate_squared_terms"] += len(image)
        error = sum(((u-v)**2 for u,v in zip(image,target)),Q())+c
        a,b = exponential(-Q(2)-Q(2)*(token==label)+error/Q(32))
        lo += beta*a;hi += beta*b
    return lo,hi
