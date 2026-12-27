"""Exact four-way nonidentification, including the optimal hedge and noisy pilot value."""
from fractions import Fraction as F
from itertools import product,combinations
from math import prod,log
import json

BITS=list(product((0,1),repeat=4))
TREES=[(i,j,k) for i,j,k in product(range(4),repeat=3) if i!=j and i!=k]
RATE=[F(x,100) for x in (95,80,65,40)]
PRICE=[F(x,100) for x in (113,116,116,109)]


def cost(tree,errors):
    i,j,k=tree
    u=k if errors[i] else j
    success=prod(RATE[a] if a in (i,u) else 0 for a,b in enumerate(errors) if b)
    return PRICE[i]*PRICE[u]*(20-19*success)


def loss(t):
    a,b=t
    return (float(log(float(a))/log(20)),float(log(float(b))/log(20)))


def hedge(points):
    trials=[]
    for i,(a,b) in enumerate(points):
        trials.append((max(a,b),i,i,F(1)))
        for j,(c,d) in enumerate(points[:i]):
            if b-a+c-d==0:
                continue
            w=(c-d)/(b-a+c-d)
            if 0<=w<=1:
                trials.append((a*w+c*(1-w),i,j,w))
    opt,i,j,w=min(trials)
    # For every possible sign probability, take the smallest expected loss.
    line={F(0),F(1)}
    for (a,b),(c,d) in combinations(points,2):
        if a-b-c+d:
            p=(d-b)/(a-b-c+d)
            if 0<=p<=1:
                line.add(p)
    val,p=max((min(x*a+(1-x)*b for a,b in points),x) for x in line)
    assert val==opt
    return dict(rows=[TREES[i],TREES[j]],probability=str(w),worst_positive_prior=str(p),
                optimum=str(opt),ce=log(float(opt))/log(20))


def run():
    laws=[[(1+F(s,10)*(-1)**sum(b))/16 for b in BITS] for s in (9,-9)]
    for ix in combinations(range(4),3):
        for z in product((0,1),repeat=3):
            assert all(sum(a for a,b in zip(p,BITS) if tuple(b[i] for i in ix)==z)==F(1,8) for p in laws)
    mat=[tuple(sum(cost(t,b)*w for b,w in zip(BITS,p)) for p in laws) for t in TREES]
    def choose(post):
        v=sorted((post*a+(1-post)*b,i) for i,(a,b) in enumerate(mat))
        return dict(tree=TREES[v[0][1]],gap=str(v[1][0]-v[0][0]),moment=str(v[0][0]),ce=log(float(v[0][0]))/log(20))
    plus,minus=choose(1),choose(0)
    assert plus["tree"]!=minus["tree"] and min(F(q["gap"]) for q in (plus,minus))>0
    blind=choose(F(1,2))
    def pilot(e):
        # The pilot is from a different request under the same hidden sign.
        a=F(9,10)*(1-2*e)**4
        x,y=choose((1+a)/2),choose((1-a)/2)
        m=(F(x["moment"])+F(y["moment"]))/2
        return dict(error=float(e),trees=[x["tree"],y["tree"]],moment=str(m),
             maximum_price=log(float(F(blind["moment"])/m))/log(20))
    return dict(known=[plus,minus],blind=blind,hedge=hedge(mat),
                pilot=[pilot(F(e,100)) for e in (0,5,10,15,25,50)],
                table=[[t,str(a),str(b)] for t,(a,b) in zip(TREES,mat)])


if __name__=="__main__":
    with open("result.json","w") as f:
        json.dump(run(),f,separators=(",",":"))
