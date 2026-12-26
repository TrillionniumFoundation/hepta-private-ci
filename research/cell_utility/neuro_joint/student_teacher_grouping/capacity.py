"""Three balanced groups. Integer dual witnesses certify each assignment after SciPy solves it."""
from itertools import combinations_with_replacement

import numpy as np
from scipy.optimize import linear_sum_assignment

from ..student_teacher_sharing import native as n

check = n.check


def pareto(values):
    keep = []
    for j,row in enumerate(values.T):
        comparisons = values>=row[:,None]
        if any(k<j or np.any(values[:,k]>row) for k in np.flatnonzero(comparisons.all(axis=0)) if k!=j):
            continue
        keep.append(j)
    check(bool(keep))
    return keep


def assignment(points):
    count,k = points.shape
    check(k==3 and count%3==0 and points.dtype==np.int64)
    width = count//3
    rows,cols = linear_sum_assignment(np.repeat(points,width,axis=1),maximize=True)
    check(np.array_equal(rows,np.arange(count)))
    group = cols//width
    check(np.all(np.bincount(group,minlength=k)==width))
    # beta[h] >= beta[g]+max_i(u[i,h]-u[i,g]) over i allocated to g.
    gap = points-points[rows,group][:,None]
    edges = np.stack([gap[group==g].max(axis=0) for g in range(k)])
    beta = np.zeros(k,dtype=np.int64)
    for _ in range(k-1):
        beta = (beta[:,None]+edges).max(axis=0)
    alpha = points[rows,group]-beta[group]
    check((alpha[:,None]+beta>=points).all())
    optimum = int(points[rows,group].sum())
    check(int(alpha.sum()+width*beta.sum())==optimum)
    return optimum,tuple(map(int,group)),tuple(map(int,beta))


def optimize(data):
    matrix = np.asarray(data,dtype=np.int64)
    check(matrix.ndim==2 and matrix.shape[0]%3==0 and np.max(np.abs(matrix))<=128*110)
    keep = pareto(matrix)
    winner,best,proof = (),None,[]
    skipped,solved = 0,0
    for choice in combinations_with_replacement(keep,3):
        scores = matrix[:,choice]
        limit = int(scores.max(axis=1).sum())
        if best is not None and limit<=best:
            skipped += 1
            proof.append((choice,limit))
            continue
        value,group,prices = assignment(scores)
        solved += 1
        proof.append((choice,value,group,prices))
        if best is None or value>best:
            best,winner = value,choice
    return winner,best,dict(kept=len(keep),triples=skipped+solved,upper_pruned=skipped,certified=solved,
                            witness=n.root(proof),candidate=winner,value=best)


def locate(data,choice,want):
    matrix = np.asarray(data,dtype=np.int64)
    value,group,prices = assignment(matrix[:,choice])
    check(value==want)
    result = tuple(tuple(j for j,g in enumerate(group) if g==k) for k in range(3))
    # Re-fitting the full menu on each block cannot surpass the joint optimum.
    cold = sum(int(matrix[list(row)].sum(axis=0).max()) for row in result)
    check(cold==want)
    return result,prices
