"""Typed decision checks for the frozen four-prediction gate, independent of HIA."""
from fractions import Fraction
from math import exp,log,factorial
from hashlib import sha256
from pathlib import Path
import json

Q, SCALE = 1<<24,1<<30


def require(ok,message):
    if not ok:
        raise ValueError(message)


def square(q,y):
    return (min(Q,max(0,int(q)))-Q*int(y))**2


def exp_bounds(loss,n):
    t = Fraction(2*loss,Q*Q)
    term = low = Fraction(1)
    for j in range(1,n+1):
        term = term*t/j
        low += term
    tail = term*t/(n+1)/(1-t/(n+2))
    return low,low+tail


def fixed(loss):
    x,y = loss//(1<<18),(loss+(1<<18)-1)//(1<<18)
    low,high = SCALE,SCALE
    for k in range(18,0,-1):
        low = SCALE+(2*x*low)//(SCALE*k)
        high = SCALE-((-2*y*high)//(SCALE*k))
    return low,high+1


def score(pred,actual):
    require(len(pred)==len(actual)>0,'length')
    loss = [(min(1.,max(0.,float(p)))-v)**2 for p,v in zip(pred,actual)]
    return [sum(loss)/len(loss),log(sum(exp(2*v) for v in loss)/len(loss))/2]


def certify(parent, child, actual, native):
    require(len(parent)==len(child)==len(actual)==4 and set(actual)<={0,1}, 'qualification')
    errors = [[square(p,y) for p,y in zip(series,actual)] for series in (parent,child)]
    total = [sum(row) for row in errors]
    bounds = [[sum(pair[k] for pair in map(fixed,row)) for k in range(2)] for row in errors]
    decision = (0 if total[1]>=total[0] or bounds[1][0]>=bounds[0][1] else
                1 if bounds[1][1]<bounds[0][0] else 2)
    require(native==[decision,*total,*bounds[0],*bounds[1]],'native arithmetic')
    require(Fraction(2**19,factorial(19))*Fraction(10,9)<Fraction(1,SCALE),'tail')
    for degree in [32,64,128]:
        intervals = [[sum(exp_bounds(q,degree)[i] for q in row) for i in range(2)] for row in errors]
        for (lo,hi),(a,b) in zip(intervals,bounds):
            require(a<=lo*SCALE<=hi*SCALE<=b,'integer interval')
        if total[1]>=total[0] or intervals[1][0]>=intervals[0][1] or sorted(errors[0])==sorted(errors[1]):
            take=False
        elif intervals[1][1]<intervals[0][0]:
            take=True
        else:
            continue
        require(decision==2 or bool(decision)==take,'analytical decision')
        qualify = [score([v/Q for v in row],actual) for row in (parent,child)]
        return dict(words=native,decision=take,degree=degree,qualify=qualify,
                    float_decision=all(a<b for a,b in zip(qualify[1],qualify[0])),
                    exact_sse_advantage=total[0]-total[1],
                    risk_sum_lower_advantage=float(intervals[0][0]-intervals[1][1]),
                    risk_sum_upper_advantage=float(intervals[0][1]-intervals[1][0]))
    raise ArithmeticError('undecided exact comparison')
