"""Exact independent F/H assignment pass probabilities on the observed decisions."""
from fractions import Fraction as F
from pathlib import Path
import math,json
def check(q,k):
    if not q:raise ValueError(k)
def read(p):
    return json.loads(zlib.decompress(base64.b64decode(Path(p).read_bytes(),validate=True)))
def load():
    # task, axis, index, rows, baseline hits, corrections, losses, allowable loss rate
    for r in json.loads(Path(__file__).with_name('group_counts.json').read_bytes()):
        yield tuple(r[:-1]+[F(r[-1])])
def binomial(n,x,d):
    if not 0<x<d:return [int(j==(n if x==d else 0))*d**n for j in range(n+1)]
    w=[(d-x)**n]
    for j in range(1,n+1):w.append(w[-1]*(n-j+1)*x//(j*(d-x)))
    check(sum(w)==d**n,'total')
    return w
def probability(q,gain,loss,budget):
    p,d=q.numerator,q.denominator
    a=binomial(gain,p,d)
    b=binomial(loss,p,d)
    for i in range(1,len(b)):b[i]+=b[i-1]
    return F(sum(w*b[min(loss,j+budget)]for j,w in enumerate(a)),d**(gain+loss))
def evaluate(rows,q):
    prob={};deltas={};problems=[]
    for task,axis,i,n,h,g,l,b in rows:
        budget=math.floor(n*b)
        ok=probability(q,g,l,budget)
        key=task,axis
        prob[key]=prob.get(key,F(1))*ok
        if axis=='person':deltas.setdefault(task,[]).append(F(g-l,n))
        problems.append((1-ok,task,axis,i,n,g,l,budget))
    lo=math.prod(prob.values())
    hi=math.prod(min(prob[t,'person'],prob[t,'class'])for t in deltas)
    mean={k:100*float(q*sum(r)/len(r))for k,r in deltas.items()}
    return dict(fraction=str(q),gain_pp=mean,min_gain_pp=min(mean.values()),pass_per_billion=[math.floor(lo*10**9),math.ceil(hi*10**9)],
        sufficient95=lo>=F(19,20),worst_five=[[t,axis,i,n,g,l,budget,float(x)]for x,t,axis,i,n,g,l,budget in sorted(problems,reverse=True)[:5]])
def upper_bound(v,lo,hi):
    # Use p=hi on all possible corrections and p=lo on all possible losses.
    x=binomial(v[5],hi.numerator,hi.denominator)
    y=binomial(v[6],lo.numerator,lo.denominator)
    for j in range(1,len(y)):y[j]+=y[j-1]
    budget=math.floor(v[3]*v[7])
    return F(sum(a*y[min(j+budget,len(y)-1)] for j,a in enumerate(x)),
             hi.denominator**v[5]*lo.denominator**v[6])
def continuous(rows,cap):
    keep=[v for v in rows if v[1]=='person' and v[7]==0]
    check(len(keep)==3 and len({v[0]for v in keep})==3,'independent people')
    lo=F(74,100000)
    edges=[lo]
    # Cover the full half-open range to the ceiling with rational intervals.
    while edges[-1]<cap:
        step=max(1,int(edges[-1]*5000))
        edges.append(min(cap,edges[-1]+F(step,100000)))
    leaves=[]
    def prove(u,v,depth):
        q=math.prod(upper_bound(row,u,v)for row in keep)
        if q>=F(19,20):
            check(depth<18,'insufficient bound')
            mid=(u+v)/2
            prove(u,mid,depth+1)
            prove(mid,v,depth+1)
        else:leaves.append((u,v,q))
    for u,v in zip(edges,edges[1:]):prove(u,v,0)
    check(leaves[0][0]==lo and leaves[-1][1]==cap and all(a[1]==b[0] for a,b in zip(leaves,leaves[1:])),'cover')
    # Above cap, even granting the two possible corrections deterministically
    # leaves the class with at most 26 tolerable losses out of 147 trials.
    tail=[v for v in rows if v[:3]==('sports','class',11)]
    check(len(tail)==1 and tail[0][5:7]==(2,147),'limiting class')
    high=upper_bound(tail[0],cap,F(1))
    check(high<F(19,20),'tail upper bound')
    return dict(above_cap_upper_per_billion=math.ceil(high*10**9),lo=str(lo),hi=str(cap),groups=[list(v[:7])for v in keep],
        intervals=len(leaves),max_upper_per_billion=math.ceil(max(r[2] for r in leaves)*10**9),
        gain_pp_exclusive=evaluate(rows,lo)['min_gain_pp'],
        sufficient_example=evaluate(rows,F(65,100000))['pass_per_billion'])
def main():
    rows=list(load())
    check(len(rows)==83,'group count')
    cost=min((b*n/(l-g),t,a,i)for t,a,i,n,h,g,l,b in rows if l>g)
    curve=[evaluate(rows,F(i,100))for i in range(1,101)if 100*cost[0]>=i]
    feasible=[x for x in curve if x['sufficient95']]
    return dict(continuous=continuous(rows,cost[0]),expected_limit=[str(cost[0]),*cost[1:]],grid=curve,sufficient_percentages=[i+1 for i,v in enumerate(curve)if v['sufficient95']],
       peak=feasible[-1]if feasible else None,edge=evaluate(rows,cost[0]),twelfth=evaluate(rows,F(1,12)))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
