"""Future-free necessary conditions for generation transfer. No outcome table accepted."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_arithmetic import sealed_load
from lineage_rule import D,fit
from lineage_source import check,digest,wire
from reg50_score import LOCK,PEERS,SECONDARY,readlock,reconstruct
from reg50_source import SITES,sample,manifest

INVALID=2**64-1
M=D*D
MAX=504*M


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="488c061b09a7f1ce2ec3f7d9f8953d049b606e2a2e8379ef126b51866b3e1104")
    here=Path(__file__).resolve().parent
    check((here/"reg53_native.json").read_bytes()==text)
    f={}
    handles=[]
    for name,item in json.loads(text)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        f.update(sealed_load(folder/(name+".so"),item,handles,{name:{"capstep":4,"capdrop":3}[name]}))
    return handles,f["capstep"],f["capdrop"]


def paths(days):
    check(len(days)==21 and all(len(day)==24 for day in days))
    count=[0]*192
    for day,rows in enumerate(days[-7:]):
        for hour,(h,b,x,z,y) in enumerate(rows):
            check(h==hour and b==int(day>=5) and all(u in (0,1) for u in (x,z,y)))
            count[8*h+4*b+2*z+y]+=1
    check(sum(count)==168)
    return count


def upper(p,q,initial,step):
    check(len(p)==len(q)==len(initial)==192 and all(type(v) is int and 0<=v<=D for a in (p,q) for v in a))
    check(sum(initial)==168 and all(type(v) is int and 0<=v<=5 for v in initial))
    state=[0]*192
    for i in range(3):
        nxt=[]
        for j in range(192):
            first=j-j%4+2*(j%2)
            v=step(p[j],q[j],state[first],state[first+1])
            check((i+1)*M<=v<=2*(i+1)*M)
            nxt.append(v)
        state=nxt
    return sum(c*(v-3*M) for c,v in zip(initial,state,strict=True))


def decide(cap,drop):
    check(1<=len(cap)<=6 and all(type(v) is int and 0<=v<=MAX for v in cap))
    val=drop(sum(cap),max(cap),len(cap))
    check(val<=5*MAX)
    return val


def run(ab,lock,native):
    handles,step,drop=load(native)
    meta,table=readlock(lock)
    check(handles and digest(meta)==LOCK and meta["coverage"] and meta["registry"]==manifest(ab,"AB"))
    record={}
    stages={}
    for g in (2,3,4):
        for s in SITES:
            phase,threshold=sample(ab,s,g)
            r=table[s,g]
            check(set(phase)=={"A","B"} and digest(phase)==r["ab"] and threshold==r["threshold"])
            check(0<=threshold[1]<500000 and r["valid"] and not r["empty"])
            forecasts=reconstruct(fit(phase["A"]),r)
            base=paths(phase["B"])
            rows={}
            for k in SECONDARY:
                p,q=forecasts["new"],forecasts[k]
                rows[k]=[sum(x!=y for x,y in zip(p,q,strict=True)),
                         -upper(q,p,base,step),upper(p,q,base,step)]
            record[s+str(g)]=dict(start=digest(base),control=rows)
        groups={}
        for s in sorted(SITES):
            group=meta["registry"][f"{s}-{g}-AB.json"]["normalized"]
            groups.setdefault(group,[]).append(s)
        unique=[v[0] for v in groups.values()]
        for tag,sites in (("six",list(SITES)),("four",list(PEERS)),("canonical",unique)):
            caps={}
            for k in SECONDARY:
                delta=[record[s+str(g)]["control"][k][2] for s in sites]
                caps[k]=decide(delta,drop)
            excluded=[k for k,v in caps.items() if v==0]
            stages[tag+str(g)]=dict(sites=sites,caps=caps,impossible=excluded,
                                    action="RejectTransfer" if excluded else "NeedsEvaluation")
    return dict(lock=LOCK,record=record,stages=stages,step_calls=len(record)*len(SECONDARY)*2*192*3,
                drop_calls=len(stages)*len(SECONDARY))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
