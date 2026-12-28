"""Exact partial pooling. Discrete shared prior, continuous per-project success probabilities."""
from fractions import Fraction as F
from math import comb,prod
from lineage_source import check
from reg88_core import Q,WEIGHTS,LEVELS,classes,context


def evidence(past):
    # Group k has prior mass 1/5, uniform s conditional on k. Common 1/5 cancels.
    masses={}
    normal=F(0)
    for k in WEIGHTS:
        den=(k+1)*prod(comb(k+n+1,n) for n,_ in past)
        nums=[prod(comb(s+y,y)*comb(k-s+n-y,n-y) for n,y in past) for s in range(k+1)]
        masses[k]=(nums,den)
        normal+=F(sum(nums),den)
    check(normal>0)
    return masses,normal


def forecast(past,g,masses,normal):
    # Pr(one particular four-bit pattern | visible past), indexed by its positive count.
    n,y=past[g]
    coeff=[F(0)]*5
    for k,(nums,den) in masses.items():
        bottom=den*prod(range(k+n+2,k+n+6))
        agg=[0]*5
        for s,mass in enumerate(nums):
            a,b=1+s+y,1+k-s+n-y
            # Rising factorial for ordered draws under Beta-Bernoulli.
            lo,hi=[1],[1]
            for j in range(4):
                lo.append(lo[-1]*(a+j))
                hi.append(hi[-1]*(b+j))
            for success in range(5):
                agg[success]+=mass*lo[success]*hi[4-success]
        for j in range(5):
            coeff[j]+=F(agg[j],bottom)
    result=[v/normal for v in coeff]
    check(min(result)>0 and sum(comb(4,j)*c for j,c in enumerate(result))==1)
    return result


def propose(past,sizes):
    masses,normal=evidence(past)
    scores=[F(0) for _ in LEVELS]
    direct={}
    for g,n in enumerate(sizes):
        if not n:
            continue
        distribution=forecast(past,g,masses,normal)
        direct[g]=[round(Q*y/(x+y)) for x,y in zip(distribution,distribution[1:])]
        for j in LEVELS:
            score=classes(context(past,g,j))
            scores[j]+=n*sum(p*c for p,c in zip(distribution,score,strict=True))
    scores=[v/(Q**2*sum(sizes)) for v in scores]
    posterior=[F(sum(nums),den)/normal for k,(nums,den) in masses.items()]
    check(sum(posterior)==1)
    return scores,direct,posterior
