"""Keep the untruncated score only at a pilot rejection, including the last-tick timeout."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import accumulate
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_masks import history as h

t,m,G,check=h.t,h.m,h.G,h.check
K,N=535,7
S,E=m.S,m.E
HISTORY=4*K+1
HERE=Path(__file__).parent
RULES=("hidden","one","independent","sizes")
FILES=("PLAN.md","__init__.py","mass.py","test_mass.py","../student_teacher_masks/history.py",
       "../student_teacher_masks/history.json","../student_teacher_renewal/results.json",
       "../student_teacher_likelihood/dynamic.py","../student_teacher_ambiguous/verify.py",
       "../student_teacher_continuation/selection.json","../student_teacher_duo/selection.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def branches(policy,tick,limit=K):
    check(1<=tick<=N)
    width=2*limit+1
    inside=policy[tick*width:(tick+1)*width]
    check(len(inside)==width and inside[0]==0 and inside[-1]==2)
    actions=bytes(2*limit)+inside+bytes([2])*(2*limit)
    check(all(x<=2 for x in actions))
    if tick==N:
        actions=actions.replace(bytes([1]),bytes([0]))
    return actions


def partition(actions,raw,scale=S,limit=K):
    width=2*limit+1
    check(len(raw)==len(actions)==6*limit+1 and sum(raw)<=scale*scale)
    bins=[x//scale for x in raw]
    active=[x if a==1 else 0 for x,a in zip(bins[2*limit:4*limit+1],actions[2*limit:4*limit+1],strict=True)]
    check(len(active)==width and active[0]==active[-1]==0)
    blocked=[v if a==0 else 0 for v,a in zip(bins[:4*limit+1],actions[:4*limit+1],strict=True)]
    winners=sum(v for v,a in zip(bins,actions,strict=True) if a==2)
    check(sum(active)+sum(blocked)+winners==sum(bins))
    return active,blocked,winners


def quantize(amount,lost,scale,delta):
    check(0<=amount<=scale-lost<=scale)
    a=delta.denominator
    b=delta.numerator*scale
    low=(G*(amount*a-b))//(a*scale)
    high=-((-G*((amount+lost)*a+b))//(a*scale))
    return (max(0,low),min(G,high))


def prefixes():
    return {a+"_to_"+b:[tuple(RULES.index(a if i<cut else b) for i in range(N)) for cut in range(N+1)]
            for a in RULES for b in RULES if (RULES.index(a)<2)!=(RULES.index(b)<2)}


class Branches:
    def __init__(self,policy,laws):
        self.actions=[None]+[branches(policy,i) for i in range(1,N+1)]
        self.laws=laws
        self.rounding=max(S-sum(row) for row in laws)+6*K+1
        check(0<=self.rounding<=10*K+2 and policy[K]==1)

    @lru_cache(None)
    def path(self,key):
        if not key:
            return [0]*K+[S]+[0]*K,[0]*HISTORY,0
        previous,declined,opening=self.path(key[:-1])
        raw=m.d.mul(previous,self.laws[key[-1]])
        active,stopped,accepted=partition(self.actions[len(key)],raw)
        new=[x+y for x,y in zip(stopped,declined,strict=True)]
        opening+=accepted
        check(0<=S-opening-sum(new)-sum(active)<=len(key)*self.rounding)
        return active,new,opening

    def curve(self,key):
        active,declined,opening=self.path(key)
        lost=S-opening-sum(declined)
        check(len(key)==N and not any(active) and not declined[0])
        entry=[quantize(x,lost,S,N*E) for x in accumulate(declined)]
        # At -3K the event is impossible even before quantizing the transition law.
        entry[0]=(0,0)
        check(all(0<=lo<=hi<=G for lo,hi in entry))
        return entry,lost


def pieces(data,proof):
    path=prefixes()
    size=16*HISTORY
    check(sha256(data).hexdigest()==proof["binary"] and len(data)==size*len(proof["streams"]))
    check(proof["files"]==identity() and proof["grid"]==G)
    tables={}
    for i,seq in enumerate(proof["streams"]):
        row=tuple(struct.iter_unpack("<QQ",data[i*size:(i+1)*size]))
        check(len(row)==HISTORY and row[0]==(0,0))
        tables[tuple(seq)]=row
    check(len(tables)==52)
    return {name:[tables[v] for v in order] for name,order in path.items()}


def run(raw,packet):
    stamp=t.start()
    files=identity()
    policy,totals,_,rows=m.audit.read(raw,packet)
    check(K==m.a.K and tuple(m.KINDS)==RULES and all(sum(v)==m.T for v in totals))
    old=h.prior.b.read("masks","history")
    check(old["files"]==h.identity())
    path=prefixes()
    keys=sorted({key for seq in path.values() for key in seq})
    check(len(keys)==52)
    clock=dict(prepare=t.elapsed(stamp))
    calc=Branches(policy,rows)
    data=[]
    measured=[]
    for seq in keys:
        entry,lost=calc.curve(seq)
        data.append(b"".join(struct.pack("<QQ",x,y) for x,y in entry))
        measured.append(dict(rounding=lost,covered=entry[-1],largest=max(y-x for x,y in entry),
                             distinct=len(set(entry))))
    blob=b"".join(data)
    record=dict(files=files,grid=G,scale=S,tv=str(E),binary=sha256(blob).hexdigest(),streams=keys,
                stats=measured,convolutions=calc.path.cache_info().currsize-1)
    curves=pieces(blob,record)
    gap=0
    for name,lines in curves.items():
        for n,probs in enumerate(old["paths"][name]):
            expect=m.a.add(*probs[:2])
            gap=max(gap,m.audit.fits(lines[min(n,N)][-1],expect))
    check(files==identity())
    clock["total"]=t.elapsed(stamp)
    return dict(record,gap=gap),blob,clock


if __name__=="__main__":
    record,data,clock=run(*(Path(p).read_bytes() for p in sys.argv[3:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    with Path(sys.argv[2]).open("xb") as out:
        out.write(data)
    print(json.dumps(record,indent=2,sort_keys=True))
