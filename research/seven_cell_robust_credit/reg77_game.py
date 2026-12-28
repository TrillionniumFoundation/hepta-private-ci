"""Finite-population adoption with an optional second evaluation. Pure Python, exact rationals."""
from fractions import Fraction as F
from itertools import product
import sys

from lineage_source import check,digest,wire

N=207
BASE=16*N*(N-1)*(N-2)*(N-3)
POLICIES=list(product(range(4),repeat=4))
KSET=(34,125,207)
PREFIX=list(product((0,1),repeat=2))


def tag(r):
    return "".join(map(str,POLICIES[r]))


def block(k,a,b,den,price):
    # Each entry is improvement over keeping 3/4, multiplied by BASE*den.
    first=(k if a else N-k)*(k-a if b else N-k-1+a)
    g=[]
    for d in (0,1):
        paths=first*(k-a-b if d else N-k-2+a+b)
        g.append(den*paths*(3-4*a)*((3+4*a)*(N-3)-8*(k-a-b-d)))
    cost=price*first*16*(N-2)*(N-3)
    return 0,sum(g),g[0]-cost,g[1]-cost


def game(c):
    denom=c.denominator*BASE
    cols=[]
    for k in range(N+1):
        cells=[block(k,a,b,c.denominator,c.numerator) for a,b in PREFIX]
        v=sum(map(max,cells))
        rows=[v-sum(x[i] for x,i in zip(cells,rule,strict=True)) for rule in POLICIES]
        check(min(rows)==0)
        cols.append(rows)
    return list(zip(*cols,strict=True)),denom


def simple(mat,rr,cc):
    # Packing LP. The columns of mat (rules) minimize, the rows (counts) maximize.
    n,m=len(rr),len(cc)
    table=[[F(1+mat[r][k]) for k in cc]+[F(i==j) for j in range(n)]+[F(1)]
           for i,r in enumerate(rr)]
    table.append([-F(1)]*m+[F(0)]*(n+1))
    basic=list(range(m,m+n))
    for _ in range(2000):
        j=next((j for j in range(n+m) if table[n][j]<0),None)
        if j is None:
            z=table[n][-1]
            check(z>0)
            p={r:table[n][m+i]/z for i,r in enumerate(rr) if table[n][m+i]}
            q={cc[j]:table[i][-1]/z for i,j in enumerate(basic) if j<m and table[i][-1]}
            return 1/z-1,p,q
        i=min((i for i in range(n) if table[i][j]>0),
              key=lambda i:(table[i][-1]/table[i][j],basic[i]))
        basic[i]=j
        pivot=table[i][j]
        head=table[i]=[x/pivot for x in table[i]]
        for a,row in enumerate(table):
            if a!=i and row[j]:
                u=row[j]
                table[a]=[x-u*y for x,y in zip(row,head,strict=True)]
    raise ValueError("simplex did not finish")


def solve(mat,scale):
    rr=[POLICIES.index((1,0,0,0))]
    cc=list(KSET)
    transpose=list(zip(*mat,strict=True))
    for _ in range(500):
        z,q,p=simple(transpose,cc,rr)
        check(sum(p.values())==sum(q.values())==1 and min([*p.values(),*q.values()])>0)
        upper=[sum(w*mat[r][k] for r,w in p.items()) for k in range(N+1)]
        lower=[sum(w*row[k] for k,w in q.items()) for row in mat]
        r=lower.index(min(lower))
        k=upper.index(max(upper))
        check(min(lower[i] for i in rr)==z==max(upper[i] for i in cc))
        if lower[r]==z==upper[k]:
            return dict(value=str(z/scale),primal={tag(r):str(w) for r,w in p.items()},
                        dual={str(k):str(w) for k,w in q.items()},active=[k for k,x in enumerate(upper) if x==z],
                        replies=[tag(i) for i,x in enumerate(lower) if x==z],visited=[len(rr),len(cc)])
        if lower[r]<z:
            check(r not in rr)
            rr.append(r)
        if upper[k]>z:
            check(k not in cc)
            cc.append(k)
    raise ValueError("missing saddle")


def prove():
    pay,scale=game(F(0))
    worst=list(map(max,pay))
    selected=POLICIES.index((1,0,0,0))
    check(worst[selected]==min(worst)==scale//16 and 16*worst[selected]==scale)
    nocost=[k for k in range(N+1) if all(max(r:=block(k,a,b,1,0))==max(r[:2]) for a,b in PREFIX)]
    check(set(KSET)<=set(nocost))
    few=[max(row[k] for k in KSET) for row in pay]
    check(min(few)==worst[selected])
    high=min(v for rule,v in zip(POLICIES,few,strict=True) if rule[-1] in (1,3))
    check(high>min(worst))
    exact={tag(i):dict(maximum=str(F(v,scale)),where=[k for k,x in enumerate(pay[i]) if x==v])
           for i,v in enumerate(worst) if v==min(worst) or tag(i) in ("1001","2003","0000","1111")}
    out=dict(n=N,pure=exact,free_saddle=solve(pay,scale),certificate=list(KSET),
             high=str(F(high,scale)),free_observer_advantage=[k for k in range(N+1) if k not in nocost],
             digest=digest(pay),paid={})
    for c in (F(1,4096),F(1,1024),F(1,256),F(1,64),F(1,16)):
        mat,den=game(c)
        check(min(map(max,mat))==F(den,16))
        out["paid"][str(c)]=solve(mat,den)
    fixed=[i for i,x in enumerate(POLICIES) if max(x)<2]
    no_read=[[pay[i][k]-min(pay[r][k] for r in fixed)
              for k in range(N+1)] for i in fixed]
    out["no_read"]=solve([no_read[fixed.index(i)] if i in fixed else [scale]* (N+1)
                          for i in range(256)],scale)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(prove()))
