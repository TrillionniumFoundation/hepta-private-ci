"""Second integration. No import from the generating code. Use scalar sums, not packed convolution."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

HERE=Path(__file__).parent
S=1<<112
KEYS=20825
E=Q(48*3*33,2<<48)
TOTAL=(1728<<48)**48
N=64
M=16
G=10**12


def check(test):
    if not test:
        raise ValueError("likelihood discrepancy")


def up(x,y):
    return -((-x)//y)


def fraction(v):
    return up(v.numerator,v.denominator)


def build(rows,b):
    # Work with positive integer powers. Find each bracket by binary search.
    k=0
    while (b+1)**k<64*b**k:
        k+=1
    digits={j:((b+1)**j,b**j) if j>=0 else (b**(-j),(b+1)**(-j)) for j in range(-3*k,3*k+1)}
    groups={j:[0,0] for j in range(-2*k,2*k)}
    high=[0,0]
    low=[0,0]
    moves=[]
    binned=[{} for _ in rows]
    for terms in zip(*rows,strict=True):
        h,_,i,_=terms
        left=-2*k-1
        right=2*k+1
        while right-left>1:
            mid=(left+right)//2
            n,d=digits[mid]
            if h*d>=i*n:
                left=mid
            else:
                right=mid
        if left==-2*k-1:
            storage=low
            chosen=-2*k
        elif left==2*k:
            storage=high
            chosen=2*k
        else:
            storage=groups[left]
            n,d=digits[left]
            chosen=left+int(2*b*h*d>(2*b+1)*i*n)
        storage[0]+=h
        storage[1]+=i
        moves.append(chosen)
        for tab,m in zip(binned,terms,strict=True):
            tab[chosen]=tab.get(chosen,0)+m
    # For l<u, upper child mass is b*(H/l-I).
    pi={j:Q(0) for j in range(-2*k,2*k+1)}
    for j,(h,i) in groups.items():
        n,d=digits[j]
        portion=Q(b*(h*d-i*n),n)
        check(0<=portion<=i)
        pi[j]+=i-portion
        pi[j+1]+=portion
    check(sum(pi.values())+high[1]+low[1]==TOTAL)
    check(sum(v*Q(*digits[j]) for j,v in pi.items())+high[0]+low[0]==TOTAL)
    model={j:fraction(v*S/TOTAL) for j,v in pi.items() if v>0}
    return k,digits,model,high,binned,struct.pack("<"+"h"*len(moves),*moves)


def backward(k,digits,pi,high):
    reward={j:up((n-d)*S,d) for j,(n,d) in digits.items()}
    extreme={j:up(S*(n*high[0]-d*high[1]),d*TOTAL) for j,(n,d) in digits.items()}
    values={}
    masks=[]
    for t in range(16,-1,-1):
        m=64-t
        previous=values
        values={j:m*max(0,reward[j]) for j in digits}
        side=[]
        for x in range(-k,k+1):
            now=m*reward[x]
            action=2 if now>0 else 0
            if t!=16 and -k<x<k:
                dot=sum(v*previous[x+j] for j,v in pi.items())
                later=up(dot,S)-S+(m-1)*extreme[x]
                if later>values[x]:
                    values[x]=later
                    action=1
            side.append(action)
        masks.append(bytes(side))
    return b"".join(reversed(masks)),Q(values[0],S)


def forward(k,actions,law):
    # Explicit edge contributions. Accumulate before flooring, even at the absorbing tails.
    weights={j:v*S//TOTAL for j,v in law.items() if v*S>=TOTAL}
    active={0:S}
    accept=[0]*17
    reject=[0]*17
    for t in range(17):
        future={}
        for x,mass in active.items():
            if x<-k:
                reject[t]+=mass
            elif x>k:
                accept[t]+=mass
            else:
                action=actions[t*(2*k+1)+x+k]
                if action==0:
                    reject[t]+=mass
                elif action==2:
                    accept[t]+=mass
                else:
                    check(t<16 and action==1)
                    for j,p in weights.items():
                        z=min(k+1,max(-k-1,x+j))
                        future[z]=future.get(z,0)+p*mass
        active={z:v//S for z,v in future.items() if v>=S}
    missed=S-sum(accept)-sum(reject)
    check(0<=missed<=16*(6*k+4))
    uses=sum((64-t)*v for t,v in enumerate(accept))
    trials=sum(t*v for t,v in enumerate(accept))+sum(t*v for t,v in enumerate(reject))
    def bound(v,limit):
        lo=max(Q(0),Q(v,S)-limit*16*E)
        hi=min(Q(limit),Q(v+limit*missed,S)+limit*16*E)
        return lo,hi
    return dict(declare=bound(sum(accept),1),pilot=bound(trials,16),active=bound(uses,64),
                sent=bound(uses+trials,64)),missed


def verify(data,packet):
    source=json.loads((HERE/"selection.json").read_bytes())
    laws=json.loads((HERE/"../student_teacher_decide/laws.json").read_bytes())
    check(source["scale"]==G and source["precision"]==S and Q(source["variation"])==E)
    for name,digest in source["files"].items():
        check(sha256((HERE/name).read_bytes()).hexdigest()==digest)
    check(sha256(data).hexdigest()==laws["mass"] and len(data)==4*KEYS*360)
    flat=[int.from_bytes(data[i:i+360],"little") for i in range(0,len(data),360)]
    rows=[flat[j:j+KEYS] for j in range(0,len(flat),KEYS)]
    check(all(min(row)>0 and sum(row)==TOTAL for row in rows))
    best=Q(source["binary"],G)
    chosen=None
    ceiling=Q(64)
    for base in (16,32,64,128):
        result=source["trials"][str(base)]
        k,digits,pi,tail,measures,moves=build(rows,base)
        check(k==result["radius"] and sha256(moves).hexdigest()==result["table"]["digest"])
        actions,upper=backward(k,digits,pi,tail)
        check(sha256(actions).hexdigest()==result["policy"]["digest"])
        elevated=upper+128*16*E
        check(fraction(G*elevated)==result["elevated"])
        ceiling=min(ceiling,elevated)
        score={}
        for kind,law in zip(("hidden","one","independent","sizes"),measures,strict=True):
            summary,missing=forward(k,actions,law)
            report=result["mechanisms"][kind]
            check(report["missing"]==missing)
            for name,(lo,hi) in summary.items():
                check(report["measures"][name]==[-fraction(-G*lo),fraction(G*hi)])
            score[kind]=summary
        admitted=max(score[key]["declare"][1] for key in ("independent","sizes"))<=Q(1,20)
        check(admitted==result["admitted"])
        lower=score["hidden"]["active"][0]-score["independent"]["sent"][1]
        check(-fraction(-G*lower)==result["lower"] and lower<=elevated)
        if admitted and lower>best:
            chosen,best=base,lower
        if base==source["selected"]:
            check(moves+actions==packet)
        print(base,k,file=sys.stderr,flush=True)
    check(chosen==source["selected"] and -fraction(-G*best)==source["lower"])
    check(fraction(G*ceiling)==source["upper"] and fraction(G*(ceiling-best))==source["gap"])
    check(sha256(packet).hexdigest()==source["packet"]["digest"])
    return dict(selected=chosen,keys=KEYS,lower=source["lower"],upper=source["upper"],
                grid=G,actions_and_probabilities=True)


if __name__=="__main__":
    print(json.dumps(verify(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True))
