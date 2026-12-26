"""Simplex for min_row max_col nonnegative rational regret, with witnesses."""
from fractions import Fraction as F
from ..direct_flight.simulator import check


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def play(rows):
    # Add one to all regrets to produce a strictly positive matrix.
    # max sum(x) subject to transpose(A) x <= 1, x >= 0
    # min sum(y) subject to A y >= 1, y >= 0
    n,d = len(rows),len(rows[0])
    check(all(len(row)==d and min(row)>=0 for row in rows),"regret")
    basis = [n+i for i in range(d)]
    table = [[F(1+x[j]) for x in rows]+[F(i==j) for i in range(d)]+[F(1)]
             for j in range(d)]
    objective = [F(-1)]*n+[F(0)]*(d+1)
    turns = 0
    while True:
        index = next((i for i,v in enumerate(objective[:-1]) if v<0),None)
        if index is None:
            break
        _,_,pivot = min((line[-1]/line[index],basis[i],i)
                        for i,line in enumerate(table) if line[index]>0)
        divisor = table[pivot][index]
        row = [z/divisor for z in table[pivot]]
        basis[pivot] = index
        for i,line in enumerate(table):
            if i!=pivot and line[index]:
                scale = line[index]
                table[i] = [v-scale*w for v,w in zip(line,row,strict=True)]
        table[pivot] = row
        scale = objective[index]
        objective = [v-scale*w for v,w in zip(objective,row,strict=True)]
        turns += 1
    total = objective[-1]
    action = [F(0)]*n
    for i,label in enumerate(basis):
        if label<n:
            action[label] = table[i][-1]/total
    law = [v/total for v in objective[n:-1]]
    value = 1/total-1
    check(min(action)>=0 and min(law)>=0 and sum(action)==sum(law)==1,"probabilities")
    check(max(dot(col,action) for col in zip(*rows,strict=True))==value,"upper")
    check(min(dot(row,law) for row in rows)==value,"restricted lower")
    return value,tuple(action),tuple(law),turns
