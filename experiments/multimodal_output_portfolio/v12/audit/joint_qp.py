"""Small exact rational reference. All non-null directions must be jointly composable."""
from fractions import Fraction as Q
from itertools import combinations
import json


def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)),Q(0))


def gauss(rows):
    a = [[Q(x) for x in r] for r in rows]
    n = len(a)
    assert all(len(r)==n+1 for r in a)
    for j in range(n):
        pivot = next((r for r in range(j,n) if a[r][j]),None)
        if pivot is None:
            return None
        a[j],a[pivot] = a[pivot],a[j]
        a[j] = [x/a[j][j] for x in a[j]]
        for r in range(n):
            if r!=j and a[r][j]:
                a[r] = [x-a[r][j]*y for x,y in zip(a[r],a[j])]
    return [r[-1] for r in a]


def joint(score,penalty,*,caps=None,limits=(),fees=None,max_selected=None):
    """Maximize s.x - x' R x - fixed fees on a bounded polytope. Last slot is NoChange."""
    n = len(score)
    if not 1<=n<=4 or len(penalty)!=n or any(len(row)!=n for row in penalty):
        raise ValueError("one through four directions")
    score = list(map(Q,score))
    H = [list(map(Q,row)) for row in penalty]
    if H!=[list(row) for row in zip(*H)]:
        raise ValueError("symmetric penalty")
    fees = [Q(0)]*n if fees is None else list(map(Q,fees))
    caps = [Q(1)]*n if caps is None else list(map(Q,caps))
    k = n+1 if max_selected is None else max_selected
    if (len(fees)!=n or len(caps)!=n or min(fees+caps)<0 or max(caps)>1
            or type(k)!=int or not 1<=k<=n+1):
        raise ValueError("fee, cap or cardinality")
    constraints = [(tuple(map(Q,row)),Q(bound)) for row,bound in limits]
    if any(len(row)!=n or bound<0 for row,bound in constraints):
        raise ValueError("invalid linear limits")
    constraints.append(((Q(1),)*n,Q(1)))
    for j in range(n):
        unit = tuple(Q(i==j) for i in range(n))
        constraints.extend([(unit,caps[j]),(tuple(-x for x in unit),Q(0))])
    best = (Q(0),(Q(0),)*n)
    for count in range(n+1):
        for active in combinations(constraints,count):
            # On the relative interior of each face the payoff is differentiable.
            equations = [[2*x for x in H[i]]+[r[i] for r,b in active]+[score[i]] for i in range(n)]
            equations.extend([list(r)+[0]*count+[b] for r,b in active])
            candidate = gauss(equations)
            if candidate is None:
                continue
            x = tuple(candidate[:n])
            if any(dot(x,r)>b for r,b in constraints):
                continue
            if sum(v>0 for v in x)+int(sum(x)<1)>k:
                continue
            value = dot(x,score)-dot(x,[dot(x,r) for r in H])-sum(c for c,v in zip(fees,x) if v)
            best = max(best,(value,x))
    return best[0],best[1]+(1-sum(best[1]),)


def example():
    score = [Q(3,4),Q(5,8)]
    penalty = [[Q(1,4),0],[0,Q(1,4)]]
    # First direction's individual stationary point is 3/2, larger than the cap.
    first = min(Q(1),score[0]/(2*penalty[0][0]))
    greedy = first*score[0]-first*first*penalty[0][0]
    optimum,weights = joint(score,penalty)
    assert optimum-greedy==Q(9,128) and weights==(Q(5,8),Q(3,8),0)
    return dict(greedy=str(greedy),joint=str(optimum),gap=str(optimum-greedy),
                q32_weights=[int(v*2**32) for v in weights])


if __name__=="__main__":
    print(json.dumps(example(),indent=2))
