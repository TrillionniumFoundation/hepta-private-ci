"""Independent integer primal-dual audit and information limit for tests on the same 64 observables."""
from fractions import Fraction as Q
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_ambiguous import verify as old

HERE=Path(__file__).parent
NAMES,T,E,check=old.NAMES,old.a.T,old.a.E,old.check
R,D,V=10**15,1<<46,65535
HISTORIES=16,64,256,1024,4096


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def project(record,rows):
    raw=bytes.fromhex(record["packet"])
    check(len(raw)==142 and sha256(raw).hexdigest()==record["checksum"])
    u=list(struct.unpack("<71H",raw))
    cuts,table=u[:7],u[7:]
    check(cuts==[x+1070 for x in record["cuts"]] and table==record["score"])
    check(cuts==sorted(cuts) and cuts[0]==0 and cuts[-1]==2139)
    interior=sum(sum(row[1:2140]) for row in rows)
    for t,k in enumerate(cuts[1:6],1):
        before=sum(sum(row[1:k]) for row in rows)
        check(before*6<interior*t<=6*(before+sum(row[k] for row in rows)))
    bins={}
    for tag,row in zip(NAMES,rows,strict=True):
        edge=[-1,*cuts,2140]
        bins[tag]=[sum(row[l+1:r+1]) for l,r in zip(edge[:-1],edge[1:],strict=True)]
        check(sum(bins[tag])==T)
    return table,bins


def populations(bins):
    labels={}
    count=0
    for i,v in enumerate(NAMES):
        for j,w in enumerate(NAMES):
            if (i>=2)==(j>=2):
                continue
            for t in range(65):
                x,y=(v if t>=32 else w),(v if t>=33 else w)
                pair=x+"_"+y
                event=(i>=2 and t==32)
                if pair not in labels:
                    labels[pair]=(event,[a*b for a in bins[x] for b in bins[y]])
                check(labels[pair][0]==event)
                count+=1
    check(len(labels)==12 and count==520)
    return labels


def vertex_law(dual,profiles,hi):
    coeff={}
    p=95 if hi else 75
    check(all(type(x)==int and x>0 for x in dual.values()) and sum(dual.values())==D)
    for key,value in dual.items():
        if "/" in key:
            good,bad=key.split("/")
            check(profiles[good][0] and not profiles[bad][0])
            coeff[good]=coeff.get(good,0)+p*value
            coeff[bad]=coeff.get(bad,0)+(100-p)*value
        else:
            check(profiles[key][0]==hi)
            coeff[key]=coeff.get(key,0)+100*value
    check(sum(coeff.values())==100*D)
    amount=sum(weight for key,weight in coeff.items() if profiles[key][0])
    check(amount>=p*D if hi else amount<=p*D)
    result=[sum(x*profiles[key][1][j] for key,x in coeff.items()) for j in range(64)]
    check(sum(result)==T**2*100*D)
    return result,amount


def floor(x):
    return (R*x)//1


def affinity(left,right):
    d=sum(left)
    check(d==sum(right))
    delta=2*E
    # Each coordinate on the true public law loses at most the two-board TV error.
    rem=delta.numerator*d
    base=delta.denominator
    def scaled(v):
        return max(0,v*base-rem)
    value=sum(isqrt(scaled(x)*scaled(y)*R**2)//(d*base) for x,y in zip(left,right,strict=True))
    check(0<=value<=R)
    return value


def excluded(rho,a,b):
    # True iff rho > sqrt(a(1-b))+sqrt((1-a)b), with a+b<=1.
    check(0<=a<=1 and 0<=b<=1)
    if a+b>=1:
        return False
    z=rho*rho-a*(1-b)-b*(1-a)
    return z>0 and z*z>4*a*b*(1-a)*(1-b)


def tradeoff(rho,target):
    low=-1
    high=R
    while high-low>1:
        mid=(high+low)//2
        if excluded(rho,target,Q(mid,R)):
            low=mid
        else:
            high=mid
    return max(0,low)


def power(bound):
    current=R
    a,b=Q(1,1024),Q(1,20)
    holds=0
    trials={}
    for n in range(1,max(HISTORIES)+1):
        current=(current*bound)//R
        if excluded(Q(current,R),a,b):
            holds=n
        if n in HISTORIES:
            trials[n]=dict(affinity=current,
                           miss=tradeoff(Q(current,R),a),admit=tradeoff(Q(current,R),b))
    return dict(affinity=bound,necessary=holds+1,trials=trials)


def moments(data,table):
    book={}
    for group in (False,True):
        raw=[hist for out,hist in data.values() if out==group]
        first=[Q(sum(x*y for x,y in zip(row,table,strict=True)),T**2) for row in raw]
        second=[Q(sum(x*y*y for x,y in zip(row,table,strict=True)),T**2) for row in raw]
        book[int(group)]=dict(minimum=str(max(0,min(first)-2*E*V)),
                              maximum=str(min(V,max(first)+2*E*V)),
                              second=str(min(V**2,max(second)+2*E*V**2)))
    return dict(groups=book,unit=V,limits=[0,V])


def compare(groups):
    low,high=[groups[j] if j in groups else groups[str(j)] for j in (0,1)]
    def get(side,tag):
        return Q(side[tag])
    width=get(high,"maximum")-get(low,"maximum")
    slope=get(high,"minimum")-get(low,"minimum")
    null=get(low,"maximum")+Q(3,4)*max(0,width)
    test=get(high,"minimum")-Q(1,20)*max(0,slope)
    return test-null


def run(raw,packet):
    entry=read("fit")
    check(entry["weights"]==D and entry["grid"]==R)
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in entry["files"].items()))
    _,weights,_,_=old.read(raw,packet)
    table,group=project(entry,weights)
    data=populations(group)
    left,p=vertex_law(entry["dual"][0],data,False)
    right,q=vertex_law(entry["dual"][1],data,True)
    bounds=moments(data,table)
    check(min(table)==0 and max(table)==V)
    value=compare(bounds["groups"])/V
    upper=Q(sum(abs(u-v) for u,v in zip(left,right,strict=True)),2*sum(left))+4*E
    check(floor(value)==entry["certificate"]["separation"][0])
    check(-floor(-upper)==entry["certificate"]["separation"][1])
    check(value<=upper)
    earlier=read("../student_teacher_survey/verified")
    summary={"paired":floor(value)}
    for label in ("positive","calibrated"):
        spec=earlier[label]
        summary[label]=floor(compare(spec["groups"])/(spec["limits"][1]-spec["limits"][0]))
    information=power(affinity(left,right))
    return dict(source=sha256((HERE/"fit.json").read_bytes()).hexdigest(),grid=R,info=information,
                probabilities=[str(Q(n,100*D)) for n in (p,q)],bounds=bounds,separation=summary,
                optimum=-floor(-upper))


if __name__=="__main__":
    print(json.dumps(run(*(Path(x).read_bytes() for x in sys.argv[1:3])),indent=2,sort_keys=True))
