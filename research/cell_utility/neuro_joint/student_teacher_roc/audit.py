"""Independent standard-library check of all final dyadic ROC segments and the delivered tree."""
from fractions import Fraction as Q
from functools import cmp_to_key
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import struct
import sys

HERE=Path(__file__).parent
T=16
N=64
KEYS=20825
D=(1728<<48)**48
EPS=Q(48*3*33,2<<48)
P=10**15
W=10**12


def check(ok):
    if not ok:
        raise ArithmeticError("ROC certificate failed")


def opt(pos,neg):
    # Propagate path probabilities from the root. Pay each pilot when read.
    check(0<=neg<=pos<=P)
    costs=[]
    for p in (pos,neg):
        layer=[[1]]
        for k in range(T):
            previous=layer[-1]
            layer.append([v*(P-p) for v in previous]+[previous[-1]*p])
        costs.append(layer)
    future=[]
    unit=1
    for t in range(T,-1,-1):
        new=[]
        for k in range(t+1):
            a=costs[0][t][k]
            b=costs[1][t][k]
            best=max(0,(N-t)*(a-b)*unit)
            if future:
                best=max(best,future[k]+future[k+1]-b*unit)
            new.append(best)
        future=new
        unit*=P
    return future[0]


def bound(h,i,splits):
    # Each split replaces exactly one currently uncovered interval by two halves.
    remaining={(k,0,0) for k in range(KEYS)}
    for code in splits:
        j,n,index=code
        remaining.remove(tuple(code))
        remaining.add((j,n+1,index*2))
        remaining.add((j,n+1,index*2+1))
    check(len(remaining)==KEYS+len(splits))
    best=0
    for j,n,k in remaining:
        parts=1<<n
        numer=(parts-k)*i[j]+k*i[j+1]
        last=(parts-k-1)*h[j]+(k+1)*h[j+1]
        denominator=parts*D
        neg=numer*P//denominator
        pos=(last*P+denominator-1)//denominator
        best=max(best,opt(pos,neg))
    high=Q(best,P**T)+2*T*N*EPS
    return -((-W*high.numerator)//high.denominator),len(remaining)


def policy(rows):
    check(len(rows)==T+1 and all(len(v)==k+1 for k,v in enumerate(rows)))
    values=[]
    distribution=[[0,0,0] for _ in range(T+1)]
    for bits in product((0,1),repeat=T):
        for j,row in enumerate(rows):
            action=row[sum(bits[:j])]
            if action!="T":
                break
        check(action in ("A","L"))
        point=(1,N-j,N) if action=="A" else (0,0,j)
        values.append(point)
        location=distribution[sum(bits)]
        for k,x in enumerate(point):
            location[k]+=x
    for j,row in enumerate(values):
        for k in range(T):
            if j&(1<<k):
                before=values[j^(1<<k)]
                check(all(x<=y for x,y in zip(before,row,strict=True)))
    return distribution


def expectation(counts,p):
    return [Q(sum(row[j]*p**n*(P-p)**(T-n) for n,row in enumerate(counts)),P**T) for j in range(3)]


def verify(data):
    record=json.loads((HERE/"selection.json").read_bytes())
    laws=json.loads((HERE/"../student_teacher_decide/laws.json").read_bytes())
    check(record["scale"]==W and record["probability_grid"]==P)
    for file,digest in record["files"].items():
        check(sha256((HERE/file).read_bytes()).hexdigest()==digest)
    check(sha256(data).hexdigest()==laws["mass"] and len(data)==4*KEYS*360 and Q(laws["variation"])==EPS)
    flat=[int.from_bytes(data[i:i+360],"little") for i in range(0,len(data),360)]
    columns=[flat[i:i+KEYS] for i in range(0,len(flat),KEYS)]
    check(all(sum(row)==D and min(row)>0 for row in columns))
    h,o,i,z=columns
    def compare(left,right):
        r=h[right]*i[left]-h[left]*i[right]
        return (r>0)-(r<0) or left-right
    order=sorted(range(KEYS),key=cmp_to_key(compare))
    check(sha256(struct.pack("<"+"H"*KEYS,*order)).hexdigest()==record["order"])
    first=[0]
    second=[0]
    for j in order:
        first.append(first[-1]+h[j])
        second.append(second[-1]+i[j])
    upper,count=bound(first,second,record["cover"])
    check(upper==record["upper"])
    bits=bytes.fromhex(record["signal"])
    check(len(bits)==2604 and bits[-1]<2 and sha256(bits).hexdigest()==record["digest"])
    accepted={j for j in range(KEYS) if bits[j//8]&(1<<(j%8))}
    check(len(accepted)==record["active"] and set(order[:record["origin"]])==accepted)
    states=policy(record["adaptive"]["policy"])
    outcomes={}
    for name,column in zip(("hidden","one","independent","sizes"),columns,strict=True):
        p=Q(sum(column[j] for j in accepted),D)
        lo,hi=record["rates"][name]
        check(Q(lo,P)<=p-EPS and Q(hi,P)>=p+EPS)
        outcomes[name]=expectation(states,lo if name=="hidden" else hi)
    for name in ("independent","sizes"):
        check(outcomes[name][0]<=Q(1,20))
    value=outcomes["hidden"][1]-outcomes["independent"][2]
    check(record["lower"]<=value*W<record["lower"]+1 and value*W<=upper)
    return dict(intervals=count,lower=record["lower"],upper=upper,scale=W,all_constraints=True)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]).read_bytes()),sort_keys=True))
