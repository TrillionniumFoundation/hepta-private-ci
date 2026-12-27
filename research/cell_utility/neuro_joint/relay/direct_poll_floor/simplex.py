"""Exact cutting planes over distributions with a strict feasible point."""
from fractions import Fraction as F
from ..direct_repeated.study import check


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def maximize(matrix,rhs,obj):
    # Primal simplex from the all-slack basis. Bland's rule for both ties.
    n,m = len(obj),len(rhs)
    check(min(rhs)>=0 and len(matrix)==m,"slack start")
    basis = [n+i for i in range(m)]
    rows = []
    for i,(a,b) in enumerate(zip(matrix,rhs,strict=True)):
        check(len(a)==n,"row dimension")
        rows.append([*map(F,a),*(F(i==j) for j in range(m)),F(b)])
    last = [-F(x) for x in obj]+[F(0)]*(m+1)
    steps = 0
    while any(v<0 for v in last[:-1]):
        j = next(k for k,v in enumerate(last[:-1]) if v<0)
        cand = [(row[-1]/row[j],basis[i],i) for i,row in enumerate(rows) if row[j]>0]
        check(cand,"bounded")
        _,_,i = min(cand)
        pivot = rows[i][j]
        rows[i][:] = [v/pivot for v in rows[i]]
        for row in [*rows,last]:
            if row is rows[i] or row[j]==0:
                continue
            weight = row[j]
            row[:] = [v-weight*u for v,u in zip(row,rows[i],strict=True)]
        basis[i] = j
        steps += 1
    x = [F(0)]*(m+n)
    for k,row in zip(basis,rows,strict=True):
        x[k] = row[-1]
    x = x[:n]
    y = last[n:-1]
    check(min(x)>=0 and min(y)>=0 and dot(x,obj)==dot(y,rhs)==last[-1],"primal dual value")
    check(all(dot(a,x)<=b for a,b in zip(matrix,rhs,strict=True)),"primal solution")
    check(all(dot(a,y)>=b for a,b in zip(zip(*matrix,strict=True),obj,strict=True)),"dual solution")
    return x,y,steps


def certificate(dimension,oracle):
    # Class zero is the identity pattern. A uniform mixture realizes independence.
    n = dimension
    q0 = F(1,n)
    objective = [int(j==0)-q0 for j in range(n)]
    matrix,rhs = [[1]*n],[1]
    policies = []
    history = []
    while True:
        x,y,steps = maximize(matrix,rhs,objective)
        law = [a+(1-sum(x))*q0 for a in x]
        bound = law[0]
        action,tables = oracle(law)
        score = dot(law,action)
        history.append((bound,score,steps))
        if score<=0:
            break
        mean = F(sum(action),n)
        check(mean<0 and all(a!=action for a,t in policies),"independence and separation")
        policies.append((action,tables))
        matrix.append([v-mean for v in action])
        rhs.append(-mean)
    weights = y[1:]
    retained = [(u,a,t) for u,(a,t) in zip(weights,policies,strict=True) if u>0]
    for j in range(n):
        check(sum(u*a[j] for u,a,t in retained)>=int(j==0)-bound,"policy witness")
    check(retained or bound==1,"nonempty certificate")
    return bound,law,retained,history
