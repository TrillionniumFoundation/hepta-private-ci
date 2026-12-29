"""A rational lower bound valid for EVERY fixed simplex vector on pinned inputs.

All computations after recovering binary64 ratios are integer, including log
bounds. A lower bound on the maximum is obtained from ANY convex combination
of groupwise lower supporting planes. No solver optimality assumption.
"""
from fractions import Fraction
import json
from pathlib import Path
import sys

from chapter_replication import check,save,digest
from mixture_fit import index,matrix,FIT
from mixture_score import PLAN,params,PRIMARY,WEIGHTS

SCALE = 1<<62
TERMS = 14


def ceildiv(a,b):
    return -((-a)//b)


def log_two():
    z = Fraction(1,3)
    exact = sum(2*z**n/n for n in range(1,2*TERMS,2))
    k = 2*TERMS+1
    upper = exact+2*z**k/k/(1-z*z)
    return (int(exact*SCALE),ceildiv(upper.numerator*SCALE,upper.denominator))


L2,U2 = log_two()


def log_floor(a,b):
    # For a/b = 2**e * r, 1 <= r < 2, all atanh-series terms
    # for z=(r-1)/(r+1) are nonnegative. Round every one down.
    e = a.bit_length()-b.bit_length()
    if e>=0:
        b <<= e
    else:
        a <<= -e
    if a<b:
        a <<= 1
        e -= 1
    check(b<=a<2*b,"reduction")
    z = SCALE*(a-b)//(a+b)
    square = z*z//SCALE
    term = z
    y = e*(L2 if e>=0 else U2)
    for n in range(1,2*TERMS,2):
        y += (2*term)//n
        term = term*square//SCALE
    return y


def proportional(vec):
    parts = [x.as_integer_ratio() for x in vec]
    denominator = max(d for _,d in parts)
    nums = [a*(denominator//b) for a,b in parts]
    check(min(nums)>=0 and sum(nums)>0 and all(denominator%b==0 for a,b in parts),"dyadic")
    return nums


def plane(p,w,book):
    width = len(w)
    total = sum(w)
    bw = 2 if book else width
    common = 0
    slope = [0]*width
    for row in p:
        x = proportional(row.tolist())
        check(min(x)>0 and len(x)==width,"inputs")
        q = sum(c*v for c,v in zip(x,w,strict=True))
        base = x[2]+x[3] if book else sum(x)
        common += SCALE+log_floor(base*total,bw*q)
        for i,v in enumerate(x):
            slope[i] += ceildiv(SCALE*total*v,q)
    return [(common-z)//len(p) for z in slope]


def reduce_rows(values,a):
    check(sum(a)>0 and min(a)>=0,"dual")
    line = [sum(q*r for q,r in zip(a,col,strict=True))//sum(a)
            for col in zip(*values,strict=True)]
    return line,min(line)


def certify(base,extra,fit,out):
    idx = index(base,extra)
    reports = []
    for case in params(fit)["cases"]:
        s = case["seed"]
        main = case["models"]["max"]
        w = proportional(main["w"])
        a = proportional(main["dual"])
        for tag,keys in (("fit",FIT),("test",PRIMARY)):
            rows = []
            for j,k in enumerate(keys):
                p = matrix(idx,s,k)
                values = plane(p,w,j==0)
                rows.append(dict(key=k,input=idx[s,k][1]["values"],n=len(p),values=values))
            line,lower = reduce_rows([v["values"] for v in rows],a)
            print(s,tag,lower,lower/SCALE,flush=True)
            reports.append(dict(seed=s,group=tag,anchor=w,weights=a,rows=rows,
                                coefficients=line,lower=lower,strict_conflict=lower>0))
    save(out,dict(plan=PLAN,fit=WEIGHTS,script=digest(Path(__file__)),scale=SCALE,terms=TERMS,
         log2=[L2,U2],reports=reports,applies_to_cached_probabilities_only=True,
         settlement=False,production=False))


if __name__=="__main__":
    certify(*(Path(p).resolve() for p in sys.argv[1:]))
