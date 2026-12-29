"""Exact finite difference at an unobserved fourth lane. No simulator or model imported."""
from fractions import Fraction as F
import itertools
import json


def expectation(history):
    numer = denom = 0
    # Uniform graph prior. For three distinct senders the independent graph
    # has likelihood 1/8 and conditional mean 1/2 on the unused lane.
    for signs in ((1,-1,1,-1),(1,1,1,1)):
        for z in itertools.product((-1,1),repeat=4):
            mass = F(1,2)
            for i,y in enumerate(history):
                mass *= (1+F(5,8)*signs[i]*y*z[i])/2
                mass *= F(15 if z[i]==z[i+1] else 1,16)
            denom += mass
            numer += mass*(1+F(5,8)*signs[3]*z[3])/2
    return (numer+F(1,16))/(denom+F(1,8))


def compute():
    q = {(a,b):expectation((a,b,1)) for a,b in itertools.product((-1,1),repeat=2)}
    gap = sum(a*b*v for (a,b),v in q.items())
    if gap==0:
        raise ArithmeticError("no interaction")
    return {"probabilities":[[a,b,str(v)] for (a,b),v in q.items()],
            "mixed":str(gap),"decimal":float(gap),"uniform_error_lower_bound":str(abs(gap)/4)}


if __name__=="__main__":
    print(json.dumps(compute(),indent=1))
