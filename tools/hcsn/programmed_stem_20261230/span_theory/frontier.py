"""Exact two-source order audit on a synthetic Cartesian product. No external data."""
from collections import Counter
from itertools import combinations,product,groupby
from fractions import Fraction as F
import sys,json,math
from pathlib import Path
from scoring import B,Q,both,evaluate
from impulse import eneg,exact


def choose2(n):return n*(n-1)//2


def agreement(rows,competitor):
    """Sort by flow, query counts of prior smaller/greater alternative scores."""
    x=[r['flow'] for r in rows]
    y=[r[competitor] for r in rows]
    rank={v:i+1 for i,v in enumerate(sorted(set(y)))}
    fenwick=[0]*(len(rank)+1)
    def count(k):
        total=0
        while k>0:
            total+=fenwick[k]
            k-=k&-k
        return total
    def insert(k):
        while k<len(fenwick):
            fenwick[k]+=1
            k+=k&-k
    yy=[rank[v] for v in y]
    same=reverse=tied=seen=flowonly=bothtie=0
    for _,group in groupby(sorted(range(len(x)),key=x.__getitem__),key=x.__getitem__):
        g=[yy[i] for i in group]
        for k in g:
            a,b=count(k-1),count(k)
            same+=a
            reverse+=seen-b
            tied+=b-a
        for k in g:insert(k)
        both=sum(choose2(v) for v in Counter(g).values())
        bothtie+=both
        flowonly+=choose2(len(g))-both
        seen+=len(g)
    ans=dict(same_strict=same,reverse_strict=reverse,flow_tied_only=flowonly,
             competitor_tied_only=tied,both_tied=bothtie)
    assert sum(ans.values())==choose2(len(x))
    if len(x)<=625:
        direct=Counter()
        for i,j in combinations(range(len(x)),2):
            a=(x[i]>x[j])-(x[i]<x[j])
            b=(yy[i]>yy[j])-(yy[i]<yy[j])
            direct['same_strict' if a*b>0 else 'reverse_strict' if a*b<0 else
                   'flow_tied_only' if b else 'competitor_tied_only' if a else 'both_tied']+=1
        assert direct==Counter(ans)
    return ans


def rows(maxgap):
    z=[eneg(exact(i,5)) for i in range(maxgap+3)]
    att=[]
    allrows=[]
    for l,r in product(range(maxgap+1),repeat=2):
        f,h,t=map(int,B[:,l]+B[:,r])
        # Original attention is strictly increasing in the following quantity.
        # The trailing period adds z**(r+1) to the denominator.
        ratio=(z[l]+z[r])/(3-z[1]+z[r+1]-z[r+2])
        att.append((ratio.l,ratio.r,len(allrows)))
        allrows.append(dict(left=l,right=r,flow=f,fast=h,theta=t,mixture=5*h+3*t,
            square=int(B[0,l])**2+int(B[0,r])**2,distance=F(5,5+l)+F(5,5+r),
            shape_or_sentence=0))
    att.sort()
    assert all(u[1]<v[0] for u,v in zip(att,att[1:]))
    for rank,(_,_,index) in enumerate(att):
        allrows[index]['attention']=rank
    return allrows


def collision(data):
    groups={}
    for row in data:
        groups.setdefault((row['fast'],row['theta']),[]).append(row)
    def conflict(g):
        return choose2(len(g))-sum(choose2(n) for n in Counter(r['flow'] for r in g).values())
    def mistakes(g):
        return len(g)-max(Counter(r['flow'] for r in g).values())
    return dict(groups=len(groups),ambiguous=sum(conflict(g)>0 for g in groups.values()),
        flow_strict_component_pairs_equal=sum(conflict(g) for g in groups.values()),
        wrong_scalar_predictions_at_least=sum(mistakes(g) for g in groups.values()))


def witness(a,b):
    q='How many amber cedar?'
    x,y=map(lambda p:list(map(int,B[:,p[0]]+B[:,p[1]])),(a,b))
    scores=evaluate(both(a,b),q)['delta_17_minus_29']
    for idx,name in enumerate(('flow','fast','theta')):
        assert abs(scores[name]-(x[idx]-y[idx])*1.85/(math.sqrt(2)*Q))<1e-13
    assert x[0]>y[0]
    c=x[2]-y[2]
    m=x[1]-y[1]-c
    return dict(A=[a,x],B=[b,y],line=[m,c],root=str(F(-c,m)) if m else None,
                measured_flow_margin=scores['flow'])


def constraints():
    # Requiring the first answer to be strictly higher than the second
    # (alternatively reverse the paragraph order to force a strict comparison).
    out=[witness(*args) for args in [((7,19),(9,12)),((6,6),(2,22)),
                ((36,36),(33,40)),((0,99),(0,100))]]
    assert [d['line'] for d in out]==[[155,-97],[-944,590],[0,0],[0,0]]
    assert F(out[0]['root'])>F(out[1]['root'])
    return out


def audit(limit):
    data=rows(limit)
    checked=0
    if limit==24:
        # 625 complete paragraphs, each outcome checked against the original
        # reader in scoring.features. Do not infer near-equality as strict signs.
        n=len(data)
        for i,a in enumerate(data):
            b=data[(391*i+72)%n]
            p=lambda row:(row['left'],row['right'])
            gaps=evaluate(both(p(a),p(b)),'How many amber cedar?')['delta_17_minus_29']
            for key,arm in [('attention','attention'),('mixture','mixed_after'),('flow','flow'),
                            ('square','squared'),('fast','fast'),('theta','theta'),('distance','distance')]:
                expected=(a[key]>b[key])-(a[key]<b[key])
                assert gaps[arm]*expected>0 if expected else abs(gaps[arm])<1e-13
            checked+=1
    return dict(maxgap=limit,states=len(data),pairs=choose2(len(data)),checked=checked,
        collisions=collision(data),comparison={key:agreement(data,key)
         for key in ['attention','distance','fast','theta','mixture','square','shape_or_sentence']})


if __name__=='__main__':
    assert __debug__
    report=dict(witnesses=constraints(),short=audit(24),window=audit(128))
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(report,indent=1,sort_keys=True)+'\n')
