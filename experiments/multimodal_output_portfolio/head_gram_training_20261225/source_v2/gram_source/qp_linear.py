"""Deterministic exact linear algebra; no floating pivot or tolerance."""
from fractions import Fraction as Q
from qp_arithmetic import InternalFailure, Invalid


def solve_square(matrix, rhs, work, label):
    n = len(rhs)
    if len(matrix) != n or any(len(row)!=n for row in matrix):
        raise Invalid("Square linear system dimension differs")
    if n > 18:
        raise Invalid("KKT system exceeds the declared 18 coordinates")
    work.tick("linear_solves")
    work.emit("linear_system_before_solve",label=label,matrix=matrix,rhs=rhs)
    a = [list(row)+[rhs[i]] for i,row in enumerate(matrix)]
    for j in range(n):
        pivot = next((i for i in range(j,n) if a[i][j] != 0),None)
        if pivot is None:
            work.emit("linear_singular",label=label,column=j,reduced_matrix=a)
            raise InternalFailure("Exact KKT system is singular")
        if pivot != j: a[j],a[pivot] = a[pivot],a[j]
        divisor = a[j][j]
        work.tick("pivots")
        work.emit("linear_pivot",label=label,column=j,row=pivot,divisor=divisor)
        for k in range(j,n+1): a[j][k] = work.div(a[j][k],divisor)
        for i in range(n):
            if i == j or a[i][j] == 0: continue
            factor = a[i][j]
            for k in range(j,n+1):
                a[i][k] = work.sub(a[i][k],work.mul(factor,a[j][k]))
    value = tuple(a[i][n] for i in range(n))
    work.emit("linear_returned",label=label,value=value)
    return value


def rank(rows, n, work):
    work.tick("rank_tests")
    a = [list(row) for row in rows]
    if any(len(row)!=n for row in a):
        raise Invalid("Rank dimensions differ")
    at = 0
    for j in range(n):
        pivot = next((i for i in range(at,len(a)) if a[i][j] != 0),None)
        if pivot is None: continue
        a[at],a[pivot] = a[pivot],a[at]
        divisor = a[at][j]
        for k in range(j,n): a[at][k] = work.div(a[at][k],divisor)
        for i in range(at+1,len(a)):
            if a[i][j] == 0: continue
            factor = a[i][j]
            for k in range(j,n):
                a[i][k] = work.sub(a[i][k],work.mul(factor,a[at][k]))
        at += 1
        if at == len(a): break
    return at


def positive_ldl(h,work):
    n = len(h)
    work.tick("ldl_factorizations")
    lower = [[Q(i==j) for j in range(n)] for i in range(n)]
    diagonal = []
    for j in range(n):
        dj = work.sub(h[j][j],work.total(
            work.mul(work.mul(lower[j][k],lower[j][k]),diagonal[k]) for k in range(j)))
        work.emit("ldl_pivot",index=j,value=dj)
        if dj <= 0: raise Invalid("H must be exactly positive definite")
        diagonal.append(dj)
        for i in range(j+1,n):
            residual = work.sub(h[i][j],work.total(
                work.mul(work.mul(lower[i][k],lower[j][k]),diagonal[k]) for k in range(j)))
            lower[i][j] = work.div(residual,dj)
    return tuple(tuple(row) for row in lower),tuple(diagonal)
