"""Finite strictly convex column problem and exact primal/dual witness."""
from dataclasses import dataclass
from fractions import Fraction as Q
from qp_arithmetic import InternalFailure, Invalid
from qp_linear import positive_ldl


@dataclass(frozen=True)
class Problem:
    identity: str
    h: tuple
    g: tuple
    a: tuple
    b: tuple


@dataclass(frozen=True)
class Solution:
    problem: Problem
    direction: tuple
    multipliers: tuple
    witness: dict


def admit(problem,work):
    if type(problem) is not Problem or type(problem.identity) is not str or not 0<len(problem.identity)<=256:
        raise Invalid("A bounded named exact problem is required")
    if any(type(x) is not tuple for x in (problem.h,problem.g,problem.a,problem.b)):
        raise Invalid("Immutable tuple arrays are required")
    n,m = len(problem.g),len(problem.a)
    if not 1<=n<=9 or m>26 or len(problem.h)!=n or len(problem.b)!=m:
        raise Invalid("The finite dimension cap is n<=9 and constraints<=26")
    for row in problem.h+problem.a:
        if type(row) is not tuple or len(row)!=n:
            raise Invalid("Matrix row dimension differs")
    for value in problem.g+problem.b+tuple(x for row in problem.h+problem.a for x in row):
        work.checked(value)
    if any(problem.h[i][j]!=problem.h[j][i] for i in range(n) for j in range(n)):
        raise Invalid("H must be exactly symmetric")
    if any(x<0 for x in problem.b):
        raise Invalid("The zero direction must be feasible")
    factor = positive_ldl(problem.h,work)
    work.emit("problem_admitted",identity=problem.identity,h=problem.h,g=problem.g,
              a=problem.a,b=problem.b,positive_ldl=factor)
    return n,m


def verify(problem,direction,multipliers,work):
    n,m = len(problem.g),len(problem.a)
    if len(direction)!=n or len(multipliers)!=m:
        raise InternalFailure("Returned witness dimension differs")
    work.tick("kkt_checks")
    hd = tuple(work.dot(row,direction) for row in problem.h)
    slacks = tuple(work.sub(b,work.dot(row,direction)) for row,b in zip(problem.a,problem.b))
    stationarity = tuple(work.sub(work.sub(problem.g[i],hd[i]),
        work.total(work.mul(multipliers[j],problem.a[j][i]) for j in range(m))) for i in range(n))
    products = tuple(work.mul(x,y) for x,y in zip(multipliers,slacks))
    linear_gain = work.dot(problem.g,direction)
    metric_square = work.dot(direction,hd)
    objective = work.sub(linear_gain,work.div(metric_square,Q(2)))
    result = {"slacks":slacks,"stationarity":stationarity,
        "multipliers":multipliers,"complementarity":products,"direction":direction,
        "linear_gain":linear_gain,"metric_square":metric_square,"objective":objective,
        "exact_zero_direction":all(x==0 for x in direction)}
    work.emit("kkt_returned_before_assert",identity=problem.identity,record=result)
    if (any(x<0 for x in slacks) or any(x<0 for x in multipliers)
            or any(stationarity) or any(products) or linear_gain<metric_square
            or metric_square<0 or objective<0):
        raise InternalFailure("Exact primal/dual/KKT/ascent verification failed")
    return result
