"""Certify integer moment thresholds with directed logarithm series and independent powers."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_separate import audit as a

HERE=Path(__file__).parent
T,E,check=a.T,a.E,a.check
D=1<<46
M=10**18
R=10**15
LOG=10**27
OUT=10**12
BASE=Q(1025,1024)
MAX=4095
FILES=("PLAN.md","fit.py","fit.json","power.py","test_power.py","../student_teacher_separate/audit.py",
       "../student_teacher_separate/fit.json","../student_teacher_separate/audit.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def ceil(x):
    return -((-x)//1)


@lru_cache(None)
def ln(x):
    check(x>0)
    if x<1:
        lo,hi=ln(1/x)
        return -hi,-lo
    check(x<=2)
    # 2*atanh(z). Positive remainder at most twice the next power divided
    # by the next denominator and by (1-z^2).
    z=(x-1)/(x+1)
    w=z
    square=z*z
    partial=Q(0)
    for k in range(1,81,2):
        partial+=2*w/k
        w*=square
    tail=2*w/(81*(1-square))
    low=partial*LOG//1
    high=ceil((partial+tail)*LOG)
    check(high-low<=2)
    return low,high


def combine(*pairs):
    return tuple(map(sum,zip(*pairs,strict=True)))


def times(j,x):
    return (j*x[0],j*x[1]) if j>=0 else (j*x[1],j*x[0])


def round_up(lo,hi):
    check(hi[0]*hi[1]>0)
    values=[ceil(Q(u,v)) for u in lo for v in hi]
    check(min(values)==max(values))
    return values[0]


UNIT=ln(BASE)
INV_ALPHA=times(10,ln(Q(2)))
INV_BETA=combine(times(4,ln(Q(2))),ln(Q(5,4)))


def threshold(n,mean):
    # E exp(log r * S) <= mean^n. A passing integer sum is at least c.
    return round_up(combine(times(n,ln(mean)),INV_ALPHA),UNIT)


def exponent(moment,n,point,miss):
    sign=point-1 if miss else -point
    return combine(times(n,ln(moment)),times(sign,UNIT))


def probability(x):
    # exp(x) rounded up. For -32<x<0 floor a lower Taylor approximation
    # to exp(-x/128) then square seven times with downward rounding.
    if x>=0:
        return OUT
    q=min(-x,32*LOG)
    term=total=LOG
    for j in range(1,25):
        term=(term*q)//(128*LOG*j)
        total+=term
    for _ in range(7):
        total=total*total//LOG
    bound=ceil(Q(OUT*LOG,total))
    check(1<=bound<=OUT)
    return bound


def check_size(n,u,v):
    c=threshold(n,u)
    above=exponent(u,n,c,False)
    below=exponent(u,n,c-1,False)
    check(combine(above,INV_ALPHA)[1]<=0<combine(below,INV_ALPHA)[0])
    test=exponent(v,n,c,True)
    interval=combine(test,INV_BETA)
    check(interval[1]<=0 or interval[0]>0)
    return [c,probability(above[1]),probability(test[1]),interval[1]<=0]


def scan(u,v,affinity):
    logpair=times(2,ln(Q(affinity,R)))
    needed=round_up(combine(times(-1,INV_ALPHA),times(-1,INV_BETA),UNIT),logpair)
    valid=[]
    steps=[]
    digest=sha256()
    for n in range(1,16385):
        row=check_size(n,u,v)
        digest.update(struct.pack("<iqq?",*row))
        if row[3]:
            valid.append(n)
        steps.append(row)
    first=valid[0] if valid else None
    if first is not None:
        check(first>=needed)
    subset=set(a.HISTORIES)
    if first is not None:
        subset.update((max(1,first-1),first,min(16384,first+1)))
    subset.add(16384)
    return dict(needed=needed,first=first,passed=len(valid),digest=digest.hexdigest(),
                rows={n:steps[n-1] for n in sorted(subset)})


def rebuild(table,record):
    check(record["grid"]==M and record["unit"]==R)
    blob=bytes.fromhex(record["packet"])
    ref=bytes.fromhex(a.read("fit")["packet"])
    scores=list(struct.unpack("<64h",blob[14:]))
    check(len(blob)==142 and record["digest"]==sha256(blob).hexdigest() and blob[:14]==ref[:14])
    check(scores==record["score"] and min(scores)>=-MAX and max(scores)<=MAX)
    labels=record["labels"]
    check(set(labels)==set(table) and len(labels)==12 and all(table[key][0]==(idx<4) for idx,key in enumerate(labels)))
    mixes=[]
    for p,law in zip((75,95),record["choices"],strict=True):
        check(min(law)>=0 and len(law)==12 and sum(law[:4])==sum(law[4:])==D)
        joint=[0]*64
        for key,x in zip(labels,law,strict=True):
            event,row=table[key]
            q=(p if event else 100-p)*x
            for j,v in enumerate(row):
                joint[j]+=q*v
        check(sum(joint)==100*D*T*T)
        mixes.append(joint)
    for x,y,z in zip(*mixes,scores,strict=True):
        check(z==-MAX or x*BASE**(2*z-1)<=y)
        check(z==MAX or x*BASE**(2*z+1)>=y)
    rho=a.affinity(*mixes)
    check(rho==record["affinity"][0])
    return scores,rho


def bounds(table,scores):
    low=min(scores)
    high=max(scores)
    check(low<=0<=high)
    den=1024**high*1025**(-low)
    coefficients=[1025**(s-low)*1024**(high-s) for s in scores]
    gap=(max(coefficients)-min(coefficients))*2*E
    stats=[]
    for group in (False,True):
        masses=[sum(u*v for u,v in zip(row,coefficients,strict=True))
                for event,row in table.values() if event==group]
        largest=min(max(coefficients),Q(max(masses),T*T)+gap)
        stats.append(ceil(largest*M/den))
    return stats


def point(levels,p):
    return (levels[0]+p*(levels[1]-levels[0]))/Q(M)


def stress(table,scores,n,c):
    # Draw the ordered pair once and repeat it in every period. Its one-period
    # law is unchanged, but the probability of a positive decision can be large.
    result={}
    for name,(event,row) in table.items():
        if event:
            continue
        value=sum(x for x,y in zip(row,scores,strict=True) if n*y>=c)
        result[name]=max(0,(Q(value,T*T)-2*E)*OUT//1)
    return result


def run(raw,packet):
    files=identity()
    record=json.loads((HERE/"fit.json").read_bytes())
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in record["files"].items()))
    _,weights,_,_=a.old.read(raw,packet)
    _,bins=a.project(a.read("fit"),weights)
    table=a.populations(bins)
    scores,rho=rebuild(table,record)
    h=bounds(table,scores)
    back=bounds(table,[-z for z in scores])
    check(h==record["upper"] and back==record["inverse"] and h[0]<h[1] and back[0]>back[1])
    u,v=point(h,Q(3,4)),point(back,Q(19,20))
    check([str(u),str(v)]==record["probability"])
    k=record["affinity"][1]
    check((k-1)**2<u*v*R**2<=k*k)
    product=scan(u,v,rho)
    events=a.power(rho)
    witnesses={n:stress(table,scores,n,row[0]) for n,row in product["rows"].items()}
    check(files==identity())
    return dict(files=files,product=product,general=events,repeated=witnesses,grid=OUT,unit=R,
                clock=LOG,logs=dict(r=UNIT,log1024=INV_ALPHA,log20=INV_BETA))


if __name__=="__main__":
    print(json.dumps(run(*(Path(z).read_bytes() for z in sys.argv[1:3])),sort_keys=True,indent=2))
