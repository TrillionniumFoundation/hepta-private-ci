"""Rational linear programs with an initial all-slack basis and a lifted upper bound."""
from fractions import Fraction as F

O,Z = F(1),F(0)


def check(ok):
    if not ok:
        raise ArithmeticError("no exact account certificate")


def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)),Z)


def simplex(c,rows,rhs):
    """Maximize c*x with rows*x<=rhs and x>=0, given rhs>=0."""
    m,n = len(rhs),len(c)
    check(len(rows)==m and all(z>=0 for z in rhs))
    basis = [n+i for i in range(m)]
    obj = list(map(F,c))+[Z]*m
    tab = [list(map(F,row))+[F(int(i==j)) for j in range(m)]+[F(rhs[i])]
           for i,row in enumerate(rows)]
    turns = 0
    while any(gain>0 for gain in obj):
        # Bland's rule for both entering and leaving variables.
        j = next(k for k,v in enumerate(obj) if v>0)
        _,_,i = min((v[-1]/v[j],basis[t],t) for t,v in enumerate(tab) if v[j]>0)
        pivot = tab[i][j]
        reduced = [x/pivot for x in tab[i]]
        tab[i] = reduced
        basis[i] = j
        for t,v in enumerate(tab):
            if t!=i and v[j]:
                tab[t] = [x-v[j]*a for x,a in zip(v,reduced,strict=True)]
        obj = [x-obj[j]*a for x,a in zip(obj,reduced[:-1],strict=True)]
        turns += 1
    result = [Z]*(m+n)
    for k,i in enumerate(basis):
        result[i] = tab[k][-1]
    values,dual = result[:n],[-v for v in obj[n:]]
    check(min([Z,*values,*dual])>=0 and dot(c,values)==dot(dual,rhs))
    check(all(dot(row,values)<=b for row,b in zip(rows,rhs,strict=True)))
    return values,dual,turns


def cap(coeffs,mixture):
    return max([Z,*coeffs]) if mixture else sum((max(Z,c) for c in coeffs),Z)


def single(benefit,matrix):
    feasible = []
    for i,row in enumerate(matrix):
        low,high = Z,None
        for g,s in zip(benefit,row,strict=True):
            if s<0:
                low = max(low,-g/s)
            elif s>0:
                limit = -g/s
                high = limit if high is None else min(high,limit)
            elif g>0:
                high = -O
        if high is None or low<=high:
            feasible.append((low,i))
    return dict(count=len(feasible),first=min(feasible) if feasible else None)


def audit(matrix,weights,mixture):
    """Each row is an account's savings, each column a rule or one information bucket."""
    m = len(matrix)
    n = len(matrix[0])
    check(sum(weights)==1 and min(weights)>0 and all(len(row)==n for row in matrix))
    cols = list(zip(*matrix,strict=True))
    benefit = [dot(weights,col) for col in cols]
    choices = [Z]*n
    if mixture:
        part = list(range(n))
    else:
        # Purely nonnegative directions can all be granted. Discard purely negative ones.
        part = []
        for i,col in enumerate(cols):
            if min(col)>=0 and max(col)>0:
                choices[i] = O
            elif min(col)<0<max(col):
                part.append(i)
    rhs = [dot(row,choices) for row in matrix]
    rows = [[-row[j] for j in part] for row in matrix]
    if mixture:
        rows.append([O]*n)
        rhs.append(O)
    else:
        for i in range(len(part)):
            rows.append([F(int(i==j)) for j in range(len(part))])
            rhs.append(O)
    values,prices,turns = simplex([benefit[j] for j in part],rows,rhs)
    for j,p in zip(part,values,strict=True):
        choices[j] = p
    scores = [dot(row,choices) for row in matrix]
    check(min(scores)>=0 and max([Z,*choices])<=1)
    check(not mixture or sum(choices)<=1)
    multipliers = prices[:m]
    weight = [x+y for x,y in zip(weights,multipliers,strict=True)]
    support = cap([dot(weight,c) for c in cols],mixture)
    check(dot(weights,scores)==support)
    return dict(rows=m,columns=n,columns_solved=len(part),iterations=turns,
                mean=support,unrestricted=cap(benefit,mixture),
                benefiting=sum(x>0 for x in scores),
                primal=[(i,x) for i,x in enumerate(choices) if x],
                dual=[(i,y) for i,y in enumerate(multipliers) if y],
                one_account=single(benefit,matrix))


def sensitivity(gains):
    """Uniform accounts. Transport mass from the largest gain to a minimum."""
    n = len(gains)
    values = sorted(map(F,gains),reverse=True)
    mean = sum(values,Z)/n
    worst = values[-1]
    output = dict(mean=mean,minimum=worst,maximum=values[0],
                  strict_loss_possible=worst<0)
    if mean<=0:
        return dict(**output,tv=Z,contamination=Z)
    if worst>0:
        return dict(**output,tv=None,contamination=None)
    left,unit = mean,F(1,n)
    for i,g in enumerate(values):
        gap = g-worst
        if left<=gap*unit:
            delta = left/gap
            tv = i*unit+delta
            # A price on TV plus bounded extra savings from higher-priority donors.
            dual = (mean-sum((max(Z,t-worst-gap) for t in values),Z)/n)/gap
            check(0<tv<=1-unit and tv==dual)
            return dict(**output,tv=tv,contamination=mean/(mean-worst),
                        last_gap=gap,earlier_donors=i,last_amount=delta)
        left -= gap*unit
    raise ArithmeticError("missing transfer")
