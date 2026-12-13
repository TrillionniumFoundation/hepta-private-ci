"""Measure the best possible coupling of the *frozen* V9 readouts.

All proof inequalities use integer arithmetic. Floating point only proposes LP prices.
No row-level output or media is written to the report.
"""
from pathlib import Path
from fractions import Fraction as F
import itertools, sys, math, json
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'v9'))
import coupling as c
from coupling import np,m,linprog

LEVEL = F("0.2595760995175796")
D = 1 << 36
ATOMS = tuple(itertools.product(range(4), repeat=4))


def dataset(cache,extra):
    main,_=m.load_cache(cache)
    plus,_=m.load_cache(cache,extra)
    assert m.sha((extra/'events.npz').read_bytes())=='bf6f96e4d0b4c7f58ace7b238f53ea74f40a234b5cb61b5824a96a1a47414207'
    assert m.sha((extra/'sources.json').read_bytes())=='ee94bd078adc7ee0af6c4460c9cbaa8410f82d96cea40b6884dec8ce62db48fe'
    bags=[c.groups(d) for d in main]+[c.groups(plus[2],main[2])]
    assert [len(b[0]) for b in bags]==[95,31,133,54]
    return bags


def ceilq(a,b):
    return -(-a//b)


def exponential(t):
    """Enclose exp(-t) in multiples of 1/D using Bernoulli inequalities."""
    assert t>=0
    if t==0: return D,D
    n=1<<34
    g=1<<88
    a,b=t.numerator,t.denominator*n
    lo=max(0,g*(b-a)//b)
    hi=ceilq(g*b,b+a)
    for _ in range(34):
        lo=lo*lo//g
        hi=ceilq(hi*hi,g)
    return lo*D//g,ceilq(hi*D,g)


def quantized(q):
    a=np.rint(q*255).astype(np.int64)
    assert (a>=0).all() and (a<=255).all() and np.allclose(q,a/255,atol=2.e-15,rtol=0)
    return a


def scales(y):
    # Exact fitted coordinate variance, in byte-squared units.
    out=[F(1)]
    for q in y[1:]:
        b=quantized(q).reshape(-1,q.shape[-1])
        n,d=b.shape
        s=int(n*(b*b).sum()-(b.sum(0)**2).sum())
        out.append(max(F(255*255,10_000),F(s,n*n*d)))
    return out


def samples(p,y,scale):
    # For four heads, compute the lower bounds on the 256 components of
    # K(P_s,P_indep)-K(P_s,Q), on K(Q,Q), and upper bound on K(P_indep,P_indep).
    yy= [1]*16
    xx= 1
    low,high=[],[]
    for j,(pred,target,w) in enumerate(zip(p,y,scale,strict=True)):
        arr=np.concatenate([pred,target])
        b=quantized(arr) if j else arr.astype(np.int64)
        dist=((b[:,None,:]-b[None,:,:])**2).sum(-1)
        fac=F(1,4*b.shape[1])*(2 if j==0 else 1/w)
        k=[[exponential(int(a)*fac) for a in row] for row in dist]
        low.append([sum(z[0] for z in row[:4]) for row in k[:4]])
        high.append([[z[1] for z in row[4:]] for row in k[:4]])
        xx*=sum(z[1] for row in k[:4] for z in row[:4])
        yy=[old*z[0] for old,z in zip(yy,(v for row in k[4:] for v in row[4:]),strict=True)]
    const=sum(yy)//(16*D**3)-ceilq(xx,16**4*D**3)
    coef=[]
    for s in ATOMS:
        cross=sum(math.prod(high[j][s[j]][t] for j in range(4)) for t in range(4))
        same=math.prod(low[j][s[j]] for j in range(4))
        coef.append((2*same-128*cross)//(256*D**3)+const)
    return coef


def tangent_prices(coeff):
    cost=np.asarray(coeff,float)/D
    res=linprog(cost,A_eq=c.EQ,b_eq=c.RHS,bounds=(0,None),method='highs')
    if not res.success: raise ArithmeticError(res.message)
    prices=[round(float(v)*D) for v in res.eqlin.marginals]
    check=[]
    for row,value in zip(ATOMS,coeff,strict=True):
        bill=prices[0]+sum(prices[1+j*3+k] for j,k in enumerate(row) if k<3)
        check.append(bill-value)
    violation=max(0,max(check))
    return F(4*(prices[0]-violation)+sum(prices[1:]),4*D)


def weighted(rows,a):
    actors=np.unique(a)
    weights=[F(1,len(actors)*int((a==i).sum())) for i in a]
    assert sum(weights)==1
    return sum(v*w for v,w in zip(rows,weights,strict=True))


def proof(targets,pred,scale,a):
    coef=[samples(p,y,scale) for p,y in zip(zip(*pred,strict=True),zip(*targets,strict=True),strict=True)]
    # Row-wise optimization gives a stronger impossibility test than common coupling.
    row_bounds=[tangent_prices(row) for row in coef]
    lower=weighted(row_bounds,a)
    shared=tangent_prices([weighted(col,a).__floor__() for col in zip(*coef,strict=True)])
    indep=weighted([F(sum(v),256*D) for v in coef],a)
    return dict(lower_adaptive=str(lower),lower_common=str(shared),lower=float(lower),
                 fixed_lower=float(shared),independent_lower=float(indep),
                 mean_excess=float(lower-LEVEL),impossible=bool(lower>LEVEL),
                 rows_over=sum(v>LEVEL for v in row_bounds),requests=len(a))


def run(cache,extra):
    bags=dataset(cache,extra)
    tr=bags[0]
    out={}
    for key,(a,x,y,_) in zip(('dev','reference','two_phrases'),bags[1:],strict=True):
        p,scale=c.generate(tr,[x])
        h,risk=c.evaluate(p,y,scale)
        baseline=c.score(a,h,risk,c.INDEP)[:,0].mean()
        row=proof(y,p,scales(tr[2]),a)
        check=baseline-row['independent_lower']
        assert -1.e-12<check<1.e-7
        row.update(v9_indep=float(baseline),enclosure_check=float(check))
        out[key]=row
    return out


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),allow_nan=False))

