"""Prospective budget for fresh independent groups. All logarithms bracketed by rational series."""
from pathlib import Path
from fractions import Fraction as F
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from aggregate_core import check,root,emit,frozen,probabilities,COST,LIMIT,POINTS,FX,risk,avg
D=10**20
def outside(a,b):
    return F(a*D//1,D),-F((-b*D)//1,D)
def partial(x):
    # 1 <= x <= 2. 0 <= z <= 1/3.
    z=(x-1)/(x+1)
    total=sum(2*z**(2*i+1)/(2*i+1) for i in range(23))
    tail=2*z**47/(47*(1-z*z))
    return outside(total,total+tail)
LOG2=partial(F(2))
def log(x):
    x=F(x)
    check(x>0,'log')
    n=0
    while x<1:x*=2;n-=1
    while x>=2:x/=2;n+=1
    a,b=partial(x)
    u,v=sorted([n*t for t in LOG2])
    return a+u,b+v
def ceil(x):return -((-x)//1)
def brackets(a,b):
    x,y=ceil(a),ceil(b)
    check(x==y,'integer resolution')
    return x
def kl(p,q):
    vals=[(u,log(u/v))for u,v in zip(p,q) if u]
    return [sum(u*v[j]for u,v in vals) for j in (0,1)]
def bet(p,x):
    check(avg(p,x)>0,'prospective gain required')
    lo=0
    hi=int(-F(1,min(x))*2**20)
    while hi-lo>1:
        k=(lo+hi)//2
        t=F(k,2**20)
        if sum(a*b/(1+t*b)for a,b in zip(p,x))>0:lo=k
        else:hi=k
    return F(lo,2**20)
def design(p,x,eta=None,power_splits=3):
    eta=bet(p,x) if eta is None else eta
    terms=[1+eta*z for z in x]
    check(min(terms)>0,'bet')
    g=[avg(p,[log(u)[j] for u in terms])for j in (0,1)]
    Z=[avg(p,[root(1/u)[j] for u in terms])for j in (0,1)]
    cl,ch=log(20)
    limit=brackets(cl/g[1],ch/g[0])
    a,b=log(10*power_splits)
    check(Z[1]<1,'inverse moment')
    power=brackets((a+cl/2)/(-log(Z[0])[0]),(b+ch/2)/(-log(Z[1])[1]))
    return dict(eta=eta,growth=g,matching_means=limit,power90=power,moment=outside(*Z))

def lower(p,style):
    u,l,t=p
    top=kl([F(9,10),F(1,10)],[F(1,20),F(19,20)])
    if style=='loss':
        s=(1-LIMIT)/(1-l)
        q=(s*u,LIMIT,s*t)
    else:
        if style=='raw':move=(u-2*l-COST)/3
        else:
            a,b=F(0),u
            for _ in range(54):
                z=(a+b)/2
                if risk(u-z,l+z)[1]<=COST:b=z
                else:a=z
            move=b
            check(risk(u-move,l+move)[1]<=COST,'NDU null')
        q=(u-move,l+move,t)
    bottom=kl(p,q)
    return brackets(top[0]/bottom[1],top[1]/bottom[0])

def main():
    data=frozen()
    ca,cb=log(20);da,db=log(F(100,99))
    coverage=brackets(ca/db,cb/da)
    base=kl([F(9,10),F(1,10)],[F(1,20),F(19,20)])
    least=brackets(base[0]/db,base[1]/da)
    out=dict(coverage=coverage,coverage_lower=least)
    for origin in ('audio','fsdd'):
        p=probabilities(data[origin+'/negative1/parent'])
        xloss=[LIMIT,LIMIT-1,LIMIT]
        out[origin]={}
        for tag,scores in [('raw',POINTS),('risk',FX)]:
            x=[s-COST for s in scores]
            entry=dict(gain=design(p,x),harm=design(p,xloss),info_gain=lower(p,tag),info_harm=lower(p,'loss'))
            entry['necessary']=max(least,entry['info_gain'],entry['info_harm'])
            entry['equal_mean_sufficient']=max(coverage,entry['gain']['matching_means'],entry['harm']['matching_means'])
            entry['power90_sufficient']=max(coverage,entry['gain']['power90'],entry['harm']['power90'])
            entry['power90_both_sites_sufficient_each']=max(coverage,design(p,x,power_splits=6)['power90'],
                                                               design(p,xloss,power_splits=6)['power90'])
            out[origin][tag]=entry
    return out
if __name__=='__main__':emit(main())
