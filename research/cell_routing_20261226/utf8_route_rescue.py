"""Exploration on the previous panel. Profiles include full and duplicate-filtered groups."""
from itertools import product
from pathlib import Path
import sys
import numpy as np
from massive_panel import body,digest
from utf8_equal import prepare
from utf8_route_graph import adjacency,graph
from utf8_route_switch import base,dataset,profile,rescue,train,vote
from utf8_suffix import JOINED


def run(folder,prior,*args):
    data=dataset(folder,prior)
    seq,_=prepare(*args)
    table=train(seq)
    d=graph([seq[j] for j in JOINED])
    networks=dict(adjacency(d))
    configs=[("0.2",(4,12,16,16,28)),("0.4",(4,8,24,12,28)),("0.4",(4,8,36,8,32)),
             ("0.2",(4,8,24,12,32)),("0.4",(6,8,24,8,28)),("0.4",(4,8,16,6,24)),
             ("0.55",(4,8,24,10,32)),("0.4",(4,4,16,8,32))]
    gates={(width,minimum):vote(data,table,width,minimum)
           for width,minimum in product((4,8,12,16),(1,2,3))}
    results=[]
    baselines=[]
    for name,cfg in configs:
        info=base(data,networks[name],cfg)
        initial=(info[0][data["end"]],info[2])
        baselines.append(dict(graph=name,plan=cfg,**profile(data,info,initial,.0)[0]))
        for ((width,minimum),gate),rate,policy in product(gates.items(),(1/16,1/64),("all","dormant")):
            record=rescue(data,info,gate,rate,policy)
            for weight in (1/64,1/8,1/2,1.):
                meta=profile(data,info,record,weight)[0]
                results.append(dict(graph=name,plan=cfg,width=width,minimum=minimum,rate=rate,
                                    policy=policy,weight=weight,**meta))
        print(name,cfg,baselines[-1]["worst"],sum(not v["fails"] for v in results),flush=True,file=sys.stderr)
    passing=[v for v in results if not v["fails"]]
    selected={}
    for key,rows,metric in (("budget",[v for v in results if v["worst"][0]<=.5],1),
                            ("joint",passing,0),
                            ("balanced",passing,2)):
        if not rows:
            continue
        def order(r):
            if metric==2:
                return max(r["worst"][0]/.5,r["worst"][1]/.02),r["pooled"][1]
            return r["worst"][metric],r["worst"][1-metric]
        q=min(rows,key=order)
        info=base(data,networks[q["graph"]],q["plan"])
        gate=gates[q["width"],q["minimum"]]
        record=rescue(data,info,gate,q["rate"],q["policy"])
        selected[key]=dict(meta=q,groups=profile(data,info,record,q["weight"])[1])
    return dict(total=len(results),passing=len(passing),baselines=baselines,
                selector=[len(table),digest(sorted(table.items()))],selected=selected)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
