"""Simultaneous no-loss envelopes over a known, finite remaining candidate set."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import unit_stats,read_model
from .commit import elapsed
from .defer_pack import write
from .judge import restore
from .remaining import assemble,emit,replay,pin
from .routes import HERE,CASES,valid,encode

OPTIONS=("history","first","proposal","prefix","future","free")
LEGACY=("old_Z","old_prefix")
FIELDS=("shown","positive","gross","units","harmed","alerts","hits","missed","blocked")


def identify(keys,y):
    i=y.find(b"\x01")
    return () if i<0 else keys[:i+1]


def restore_masks(case,heads,groups,keys,frames):
    prior=json.loads((HERE/"adjacent_heads.json").read_bytes())["cases"][case]
    old,masks=read_model(prior["packet"],case)
    valid(old==heads)
    keep=[set(),set()]
    reject=[set(),set()]
    for ids,side,z,decisions,_ in frames:
        prefix=identify(keys[ids[0]],decisions[0])
        if prefix:
            gross,damaged=unit_stats(groups[ids[0]],decisions[0])
            key=z,*prefix
            if gross>0:
                keep[side].add(key)
            if damaged:
                reject[side].add(key)
    allowed=[p-n for p,n in zip(keep,reject,strict=True)]
    packet=write(case,heads,"Z+past",allowed)
    proof=json.loads((HERE/"defer_score.json").read_bytes())["work"][case]["schemes"]["Z+past"]
    valid(sha256(packet).hexdigest()==proof["sha256"])
    return masks,allowed,len(bytes.fromhex(prior["packet"])),len(packet)


def reward(ids,side,z,decisions,groups,keys,legacy):
    options=OPTIONS+LEGACY if legacy is not None else OPTIONS
    unsafe=[set() for _ in OPTIONS]
    data=[]
    for i,(g,y) in enumerate(zip(ids,decisions,strict=True)):
        prefix=identify(keys[g],y)
        if not prefix:
            continue
        gross,loss=unit_stats(groups[g],y)
        labels=(0,prefix[0],prefix[-1],prefix,keys[g],i)
        if loss:
            for u,l in zip(unsafe,labels,strict=True):
                u.add(l)
        data.append((i,gross,loss,y.count(1),labels))
    result={k:[Counter(),Counter()] for k in options}
    for i,gross,loss,count,labels in data:
        safe=[key not in seen for key,seen in zip(labels,unsafe,strict=True)]
        feasible=safe[3]
        if legacy is not None:
            masks,allowed,*_=legacy
            safe.extend([bool(masks[side]&(1<<z)),(z,*labels[3]) in allowed[side]])
        for method,on in zip(options,safe,strict=True):
            if method in OPTIONS:
                valid(not (on and loss))
            units=(int(on),int(on and gross>0),gross*on,loss*on,int(on and loss>0),
                   count*on,((gross+count)//5)*on,
                   gross*int(not loss and not on),gross*int(not loss and not feasible))
            bucket=dict(zip(FIELDS,units,strict=True))
            result[method][0].update(bucket)
            if i==0:
                result[method][1].update(bucket)
    return result


def evaluate(case,heads,groups,keys,frames,legacy):
    _,_,col,rate,den,*_=CASES[case]
    options=OPTIONS+LEGACY if legacy is not None else OPTIONS
    sums={method:[Counter(),Counter(),Counter()] for method in options}
    for ids,side,z,decision,charges in frames:
        node=reward(ids,side,z,decision,groups,keys,legacy)
        for method,(pairs,original) in node.items():
            extra=0
            if method in LEGACY and col==7:
                extra=rate*(legacy[2+LEGACY.index(method)]-8)
            fees=sum(charges)+extra*len(ids)
            pairs.update(candidates=len(ids),charge=fees,ticks=pairs["gross"]*den-fees)
            due=charges[0]+extra
            original.update(candidates=1,charge=due,ticks=original["gross"]*den-due,
                            full_ticks=original["gross"]*den-due*int(len(ids)==1))
            tallies=sums[method]
            tallies[0].update(pairs)
            tallies[1].update({k:F(v,len(ids)) for k,v in pairs.items()})
            tallies[2].update(original)
    for a,b in (("history","first"),("first","prefix"),("history","proposal"),
                ("proposal","prefix"),("prefix","future"),("future","free")):
        for x,y in zip(sums[a],sums[b],strict=True):
            valid(x["gross"]<=y["gross"])
    for k,(all_rows,weighted,real) in sums.items():
        valid(all_rows["blocked"]==sums["free"][0]["gross"]-sums["prefix"][0]["gross"])
        if k in OPTIONS:
            valid(all_rows["gross"]+all_rows["missed"]==sums["free"][0]["gross"])
        if k in LEGACY:
            valid(real["harmed"]==0)
        # Keep the original counters until every relation has been checked.
    compact={}
    for k,(all_rows,weighted,real) in sums.items():
        compact[k]=dict(pairs=[all_rows[t] for t in (*FIELDS,"charge","ticks")],
                     uniform=[str(weighted[t]) for t in (*FIELDS,"charge","ticks")],
                     recorded=[real[t] for t in (*FIELDS,"charge","ticks","full_ticks")])
    return compact


def score(repo):
    raw=(HERE/"remaining_actions.json").read_bytes()
    receipt=json.loads(raw)
    valid(receipt["files"]==pin())
    report={}
    for case,name,heads,groups,keys,orders,history in assemble(restore(repo)):
        state=sha256()
        frames=[]
        for i,(order,stream) in enumerate(zip(orders,history,strict=True)):
            for item in replay(case,heads,order,stream,keys):
                emit(state,i,*item)
                frames.append(item)
        valid(receipt["entries"][case][name]==[state.hexdigest(),sum(len(r[0]) for r in frames),
                                              len(frames),heads])
        legacy=restore_masks(case,heads,groups,keys,frames) if name=="old" else None
        report.setdefault(case,{})[name]=evaluate(case,heads,groups,keys,frames,legacy)
        print(case,name,flush=True)
    return dict(source=sha256(raw).hexdigest(),fields=(*FIELDS,"charge","ticks"),
                extra_recorded="full_ticks",cases=report)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    table=score(Path(sys.argv[1]))
    for suffix,body in (("",table),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("remaining_score"+suffix+".json")).open("xb") as f:
            f.write(encode(body))
