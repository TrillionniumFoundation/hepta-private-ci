"""LP proposals are floating point. The only reported bounds come from feasible rational witnesses."""
from fractions import Fraction as F

from scipy.optimize import linprog

from .train import TAGS,check


def game(name,tags):
    check(name in ("all","balanced","three","single"))
    eligible=tuple(x for x in tags if name in ("all","balanced") or
                   len(set(x))==(3 if name=="three" else 1))
    rows=[[F(1)]*len(eligible)]
    rhs=[F(1)]
    if name=="balanced":
        for j in range(3):
            for teacher in "01":
                rows.append([F(x[j]==teacher) for x in eligible])
                rhs.append(F(1,3))
    return eligible,rows,rhs


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def eliminate(eqs,rhs,hint):
    # Exact elimination, with bounded rational free variables only if needed.
    n=len(hint)
    table=[[*map(F,row),F(b)] for row,b in zip(eqs,rhs,strict=True)]
    index=[]
    for j in range(n):
        r=len(index)
        pivot=next((i for i in range(r,len(table)) if table[i][j]),None)
        if pivot is None:
            continue
        table[r],table[pivot]=table[pivot],table[r]
        table[r]=[x/table[r][j] for x in table[r]]
        for k in range(len(table)):
            if k!=r and table[k][j]:
                table[k]=[x-y*table[k][j] for x,y in zip(table[k],table[r],strict=True)]
        index.append(j)
    guess=[F(float(x)).limit_denominator(1_000_000) for x in hint]
    for i,j in enumerate(index):
        guess[j]=table[i][-1]-sum(table[i][k]*guess[k] for k in range(n) if k!=j)
    check(all(dot(x,guess)==y for x,y in zip(eqs,rhs,strict=True)))
    return guess


def solve(payoff,name):
    check(sorted(payoff)==list(TAGS))
    tags,m,b=game(name,TAGS)
    a=[list(row) for row in zip(*(payoff[key] for key in tags),strict=True)]
    check(len(a)==4 and all(type(v) is F for row in a for v in row))
    n=len(tags)
    result=linprog([0]*n+[-1],A_ub=[[-float(x) for x in row]+[1] for row in a],
                   b_ub=[0]*4,A_eq=[[float(v) for v in row]+[0] for row in m],
                   b_eq=list(map(float,b)),bounds=[(0,None)]*n+[(None,None)],
                   method="highs-ds",options={"primal_feasibility_tolerance":1e-9,
                                             "dual_feasibility_tolerance":1e-9})
    check(result.success)
    chosen=[i for i,v in enumerate(result.x[:-1]) if v>1e-10]
    tight=[j for j,v in enumerate(result.ineqlin.residual) if v<1e-9]
    used=[j for j,v in enumerate(result.ineqlin.marginals) if v< -1e-10]
    active=[i for i,v in enumerate(result.lower.marginals[:-1]) if v<1e-9]
    lhs=[[row[i] for i in chosen]+[0] for row in m]
    value=[result.x[i] for i in chosen]+[result.x[-1]]
    try:
        z=eliminate(lhs+[[a[j][i] for i in chosen]+[-1] for j in tight],b+[0]*len(tight),value)
    except (ValueError,RuntimeError,AssertionError):
        z=eliminate(lhs,b,value)
    p=[F(0)]*n
    for i,v in zip(chosen,z[:-1],strict=True):
        p[i]=v
    check(min(p)>=0 and all(dot(row,p)==v for row,v in zip(m,b,strict=True)))
    worst=[dot(row,p) for row in a]
    primal=min(worst)
    coeff=[-result.ineqlin.marginals[j] for j in used]+list(-result.eqlin.marginals)
    first=[1]*len(used)+[0]*len(m)
    mid=[[a[j][i] for j in used]+[-row[i] for row in m] for i in active]
    try:
        z=eliminate([first]+mid,[1]+[0]*len(active),coeff)
    except (ValueError,RuntimeError,AssertionError):
        z=eliminate([first],[1],coeff)
    q=[F(0)]*4
    for j,v in zip(used,z[:len(used)],strict=True):
        q[j]=v
    check(sum(q)==1 and min(q)>=0)
    dual=z[len(used):]
    gap=[dot(row,q)-dot(col,dual) for row,col in zip(zip(*a),zip(*m),strict=True)]
    dual[0]+=max(gap)
    check(all(dot(row,q)<=dot(col,dual) for row,col in zip(zip(*a),zip(*m),strict=True)))
    upper=dot(dual,b)
    check(primal<=upper)
    return dict(weights={tag:str(w) for tag,w in zip(tags,p,strict=True) if w},
                lower=str(primal),gaps=list(map(str,worst)),upper=str(upper),
                prices=list(map(str,q)),marginal_prices=list(map(str,dual)),exact=upper==primal)
