"""One causal run. A small retained-screen projection and disjoint score-only decoder."""
from pathlib import Path
import json,sys,hashlib
from split import HERE,PRIOR,check,files,assign,iterate,digest,pack,locks
from view_events import request,panel
from neuron import Motor,episode,ARMS
from score import aggregate
from finish import actual
from collections import defaultdict

def verify():
    for name in ("LOCK.json","SPLIT_LOCK.json"):
        for k,h in json.loads((HERE/name).read_bytes()).items():
            check(digest((HERE/k).read_bytes())==h,"suite drift")
    return digest((HERE/"LOCK.json").read_bytes()),locks()


def run(paths,mode):
    lock=verify()
    train,held,weather,metadata=assign(paths)
    chosen=held if mode=="held" else train if mode=="dev" else held|train
    tasks={}
    snapshots=defaultdict(dict)
    for i,t,index,row in iterate(paths,False):
        if i not in chosen:continue
        if i not in tasks:tasks[i]=request(next(z["content"] for z in row if z["role"]=="instruction"))
        check(t not in snapshots[i],"duplicate step")
        snapshots[i][t]=panel(row,tasks[i])
    check(set(snapshots)==chosen,"missing task")
    motor=Motor()
    proposals={}
    seals={k:hashlib.sha256() for k in ("development","reserved","weather","all")}
    for i in sorted(tasks):
        trace=episode(motor,tasks[i],snapshots.pop(i))
        proposals[i]=trace
        observed=pack([i,trace])
        for k,ids in (("all",chosen),("reserved",held),("weather",weather),("development",train)):
            if i in ids:seals[k].update(observed)
    closed={k:v.hexdigest() for k,v in seals.items()}
    print("sealed",closed,file=sys.stderr,flush=True)
    labels=defaultdict(dict)
    for i,t,index,row in iterate(paths,True):
        if i in chosen:labels[i][t]=actual(row)
    check(all(set(proposals[i])==set(labels[i]) for i in chosen),"missing result")
    primary=aggregate(proposals,labels,{i:"reserved" if i in held else "development" for i in chosen},ARMS)
    for g,ids in (("all",chosen),("weather",weather&chosen)):
        if ids and (g!="all" or mode=="all"):
            extra=aggregate({i:proposals[i] for i in sorted(ids)},labels,{i:g for i in ids},ARMS)
            for key in primary:primary[key].update(extra[key])
    return dict(seal=closed,lock=lock,split=metadata,mode=mode,
                hia=dict(masks=len(motor.mask),products=motor.products,updates=motor.transitions),
                **primary)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("home",type=Path)
    parser.add_argument("old",type=Path)
    parser.add_argument("--mode",choices=["held","dev","all"],default="all")
    a=parser.parse_args()
    print(json.dumps(run(files(a.home,a.old),a.mode),sort_keys=True,separators=(",",":")))
