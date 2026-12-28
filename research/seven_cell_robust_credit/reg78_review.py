"""Direct HIA probes, all rational bucket boundaries and diagnostic re-scoring of frozen Lite outcomes."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from math import lcm
from pathlib import Path
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg72_review import review
from reg77_check import action
from reg78_generate import generate

HERE=Path(__file__).resolve().parent
BAD=2**64-1
PINS=(("pairchoice",2,"0b343642d5195c3cb0c7dfbd2a9bfa8099b7bb8d4a29b86e27f4ccf72219576f"),
      ("paidprobe",4,"6f9aa605ca84570e2b5d88f5a4df0c2e1236dfd1e746f395f3eff6597fe2c6e7"))
TIERS=("free","1/4096","1/1024","1/256","1/64","1/16","skip")


def load(native,i,handles):
    raw=(native/"manifest.json").read_bytes()
    name,n,pin=PINS[i]
    check(sha256(raw).hexdigest()==pin and raw==(HERE/f"reg{77+i}_native.json").read_bytes())
    record=json.loads(raw)["artifacts"][name]
    check(sha256((HERE/record["source"]).read_bytes()).hexdigest()==record["source_sha256"])
    return sealed_load(native/(name+".so"),record,handles,{name:n})[name]


def ranges(p):
    scale=lcm(*(w.denominator for w in p.values()))
    check(0<scale<=BAD and min(p.values())>0 and sum(p.values())==1)
    left=0
    for code,w in sorted(p.items()):
        right=left+int(w*scale)
        yield left,right,code
        left=right
    check(left==scale)


def verify(pure,fn,proof):
    groups=[proof["free_saddle"],*[proof["paid"][i] for i in TIERS[1:-1]],proof["no_read"]]
    counts=[0,0,0]
    arms={"actual":{"1001":F(1)},"pure":{"1000":F(1)},"keep":{"0000":F(1)},"fit":{"1111":F(1)}}
    for a,b in product((0,1,2,BAD),repeat=2):
        check(pure(a,b)==(int(not (a or b)) if max(a,b)<2 else BAD))
        counts[0]+=1
    tables=[]
    for level,g in enumerate(groups):
        name=TIERS[level]
        arms[name]={k:F(x) for k,x in g["primal"].items()}
        intervals=list(ranges(arms[name]))
        n=intervals[-1][1]
        for lo,hi,r in intervals:
            for u in (lo,(lo+hi)//2,hi-1):
                for a,b in product(range(2),repeat=2):
                    check(fn(level,u,a,b)==int(r[2*a+b]))
                    counts[1]+=1
        for a,b in product((0,1,2,BAD),repeat=2):
            for u in (0,n-1,n,n+1,BAD):
                if max(a,b)>1 or u>=n:
                    check(fn(level,u,a,b)==BAD)
                    counts[2]+=1
        tables.append([name,[[str(i),str(j),r] for i,j,r in intervals]])
    for x in (7,8,BAD):
        for a,b in product(range(2),repeat=2):
            check(fn(x,0,a,b)==BAD)
            counts[2]+=1
    return arms,tables,counts


def tasks():
    seen=set()
    for n in range(6):
        raw=json.loads((HERE/f"reg72_batch{n}.json").read_bytes())
        summary=review(raw)
        check(summary["ix"]==n and summary["count"]==8)
        a,b,d,cold=[raw["actor"][i][2][1] for i in (1,3,5,8)]
        target=raw["actor"][7][2][1]
        for (ticket,x),(k,_,y),(j,_,z),(t,_,v),receipt in zip(a,b,d,target,cold,strict=True):
            check(ticket==k==j==t==receipt[0] and ticket not in seen)
            seen.add(ticket)
            check(action("1001",x,y,z)[0]*(1<<30)==receipt[1][4])
            yield x,y,z,v
    check(len(seen)==48)

def scores(rows,arms):
    out={}
    for name,prob in arms.items():
        scores=[]
        baseline=[]
        count=F(0)
        positive=F(0)
        worse=F(0)
        for a,b,d,c in rows:
            loss=F(0)
            for code,w in prob.items():
                p,ask=action(code,a,b,d)
                count+=w*ask
                positive+=w*(p!=3)
                loss+=w*F((p-4*c)**2,16)
                worse+=w*((p-4*c)**2>min((3-4*c)**2,(4*a-4*c)**2))
            scores.append(loss)
            baseline.append(F((action("1001",a,b,d)[0]-4*c)**2,16))
        delta=[x-y for x,y in zip(baseline,scores,strict=True)]
        delete=[(sum(delta)-sum(delta[i:i+8]))/40 for i in range(0,48,8)]
        avg=sum(scores)/48
        out[name]=dict(mean=str(avg),adopts=str(positive),queries=str(count),wrong=str(worse),
                       delete_batch=list(map(str,delete)),improvement=str(sum(delta)/48),
                       net_loss=str(avg+F(name)*count/48) if "/" in name else None)
    return out


if __name__=="__main__":
    check((HERE/"paidprobe.hepta").read_bytes()==generate().encode())
    handles=[]
    pure,fn=[load(Path(v),i,handles) for i,v in enumerate(sys.argv[1:])]
    proof=json.loads((HERE/"reg77_game.json").read_bytes())
    arms,tables,counts=verify(pure,fn,proof)
    rows=list(tasks())
    summary=scores(rows,arms)
    check(F(summary["actual"]["mean"])==F(91,256))
    prefixes=[]
    for i in range(4):
        group=[t for t in rows if 2*t[0]+t[1]==i]
        prefixes.append([len(group),sum(t[2] for t in group),sum(t[3] for t in group)])
    sys.stdout.buffer.write(wire(dict(calls=counts,intervals=tables,scores=summary,prefixes=prefixes,
                                     proof=digest(proof),outcomes=digest(rows))))
