"""Validate the versioned routed count layout on every public test prefix."""
from math import fsum,log2
from pathlib import Path
import sys

from byte_cell import events,merge,remove,wire
from byte_mix import Head,INITIAL,allowed,step
from byte_trial import GROUPS,cells,read
from massive_panel import body,require
from owner_route import Deployment


def measure(plan,table,test,disabled):
    reference=Head(table)
    panels={}
    for group in GROUPS:
        loads=[0]*4
        requests=responses=symbols=words=0
        bits=[]
        for _,lang,_,_,word in test:
            if (lang<4)!=(group=="seen"):
                continue
            words+=1
            exact=routed=INITIAL
            one=[]
            two=[]
            for keys,y in events(word):
                remote=plan.read(keys,disabled)
                if remote is None:
                    server=plan.short
                else:
                    index,server,n,m=remote
                    require(index not in disabled,"offline")
                    requests+=n
                    responses+=m
                    loads[index]+=1
                # All reachable rows match; no unseen output byte can use a different row.
                require(all(server.table.get(k)==table.get(k) for k in keys),"rows")
                legal=allowed(keys[-1])
                a=reference.values(keys,legal,y)
                b=server.values(keys,legal,y)
                p,exact=step(exact,a[2:])
                q,routed=step(routed,b[2:])
                require(a==b and p==q and exact==routed,"byte")
                one.append(-log2(p))
                two.append(-log2(q))
                symbols+=1
            require(fsum(one)==fsum(two),"string")
            bits.append(fsum(two))
        count=sum(loads)
        require(count<=symbols,"one packet pair")
        panels[group]=dict(loads=loads,requests=requests,responses=responses,
                           remote=count,local=symbols-count,symbols=symbols,words=words,
                           peak_share=max(loads)/count if count else None,
                           rate=fsum(bits)/symbols)
    return panels


def run(path,layout=Deployment):
    _,data=read(path)
    shards=cells(data["train"],178)
    table=merge(shards)
    base=layout(table)
    images=[]
    scenarios={}
    for disabled in [(),(0,),(1,),(2,),(3,)]:
        tag="normal" if not disabled else "offline"+str(disabled[0])
        scenarios[tag]=measure(base,table,data["test"],disabled)
        print(tag,file=sys.stderr,flush=True)
    for i,shard in enumerate(shards):
        reduced=remove(table,shard)
        check=merge([c for j,c in enumerate(shards) if j!=i])
        require(reduced==check,"clean retrain")
        deployed=layout(reduced)
        require(deployed.version!=base.version,"new snapshot")
        images.append(dict(version=deployed.version,storage=deployed.storage))
        scenarios["removed"+str(i)]=measure(deployed,reduced,data["test"],())
        print("remove",i,file=sys.stderr,flush=True)
    normal=scenarios["normal"]
    tails=[max(item["loads"])*5<=2*item["remote"] for item in normal.values()]
    s=base.storage
    return dict(version=base.version,storage=s,source_bytes=[wire(shard)["bytes"] for shard in shards],
                training_primary=base.demand,placement_weights=base.load,replacements=images,
                scenarios=scenarios,tests=sum(v["symbols"] for result in scenarios.values()
                                               for v in result.values()),
                decision=dict(exact=True,load=all(tails),space=s["total"]*2<=5*s["full"]))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
