"""Two paths per synthetic device. Only completed service can change eligibility."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
from time import perf_counter_ns as now
import numpy as np

from .service import (OBS,stored,tag,GROUPS,OWNERS,PILOT,B,check,HERE,metrics,
                      transport,parse,pins as service_pins)
from .band import N,FIRST,admit,size
from ..worker import Node,signal,stream,derive,key,discrete,use,frozen
from ...support import LEVELS,margin
from ...trial.train import read,dump,seed_at

FILES=("BAND_PLAN.md","band_live.py","band_panel.py","test_band_live.py",
       "band.py","fixed.py","excursions.py","risk.py","../regret.py","../simultaneous.py")


def pins():
    return {**service_pins(),**{p:sha256((HERE/p).read_bytes()).hexdigest() for p in FILES}}


def eligible(mode,info,decision):
    check(mode in ("band","narrow"))
    if not info:
        return False
    if mode=="narrow":
        return margin(*info[:2],LEVELS[0])>0
    return info[:2] in admit(decision)


def profile(source,model,group,j,exchange,seed,mode):
    impl,_,(ctx,actor,law,_),_=frozen(source,model,False)
    label=group+"/producer/"+str(j)
    env=np.random.default_rng(derive(seed,label+"/sensor"))
    coins=np.random.default_rng(derive(seed,label+"/tie"))
    tasks=sha256()
    actions=sha256()
    node=Node(j)
    log=Counter()
    meter=Counter()
    split=None
    decision=FIRST
    for p in stream(impl.w,seed,label):
        tasks.update(bytes.fromhex(key(p)))
        meter["arrivals"]+=1
        info=discrete(p)
        if not eligible(mode,info,decision):
            log[0,0,0,0]+=1
            continue
        fee=info[0]
        flip=node.choose(int(coins.integers(2)))
        meter["attempts"]+=1
        meter["fee_units"]+=fee
        result=use(ctx,actor,law,p,info,env,group,flip)
        if result is None:
            meter["failed"]+=1
            log[fee,0,0,0]+=1
            actions.update(bytes((fee,2,2,2)))
            continue
        bit,submitted,right=result
        check(submitted==int(flip)^bit)
        index=node.n
        node.accept(index,bit,submitted,right,allowed=True)
        meter["reversed"]+=int(flip)
        meter["successes"]+=int(right)
        actions.update(bytes((fee,bit,submitted,int(right))))
        actual=1 if right else -1
        straight=-actual if flip else actual
        alt=straight*(-1 if (index+j)%2 else 1)
        log[fee,actual,straight,alt]+=1
        if node.n==N:
            errors=N-meter["successes"]
            decision=size(errors)
            split=dict(errors=errors,selected=decision if mode=="band" else None,
                       arrivals=meter["arrivals"],attempts=meter["attempts"])
        if node.n in (PILOT,B):
            more=exchange(node.record(group))
            if node.n==B:
                check(not more)
            if not more:
                break
    return dict(group=group,split=split,j=j,hits=node.hits,pilot=node.pilot,n=node.n,
                actions=actions.hexdigest(),tasks=tasks.hexdigest(),meter=dict(meter),
                atoms=[[*r,a] for r,a in sorted(log.items())])


def worker(source,model,folder,group,j,mode):
    check(0<=j<OWNERS)
    seed=seed_at(HERE/"band_seed.txt")
    # Preserve parity for the alternating comparator in the original worker.
    bank,local=divmod(j,10)
    private=sha256(bytes.fromhex(seed)+bytes([bank])).hexdigest()
    def send(frame):
        key,ident,a,b=OBS.unpack(frame)
        check(key==tag(group) and ident==local)
        return signal(OBS.pack(stored(group),j,a,b))
    result=profile(source,model,group,local,send,private,mode)
    check(result["j"]==local)
    result["j"]=j
    dump(folder/(group+"-"+str(j)+".json"),result)


def analyze(dest,group,obj,mode,hashes):
    rows,more=parse(group,obj["frames"])
    docs=[]
    for j,(a,b) in enumerate(rows):
        d=read(dest,group+"-"+str(j)+".json")
        check(d["group"]==group and d["tasks"] not in hashes)
        check(d["n"]==(B if more else PILOT) and d["pilot"]==a)
        check(d["hits"]==(b if more else a))
        selection=d["split"]
        if more:
            check(selection["selected"]==(size(selection["errors"]) if mode=="band" else None))
            check(N<=selection["attempts"]<=selection["arrivals"]<d["meter"]["arrivals"])
            check(0<=d["meter"]["successes"]-N+selection["errors"]<=B-N)
        else:
            check(selection is None)
        hashes.add(d["tasks"])
        docs.append(d)
    obj.update(metrics(docs))
    obj["splits"]=[d["split"] for d in docs]
    obj["digests"]=[[d["tasks"],d["actions"]] for d in docs]
    return obj


def execute(src,model,dest,group,mode):
    workers=[]
    try:
        for j in range(OWNERS):
            workers.append(sp.Popen([sys.executable,"-B","-m",__spec__.name,
                                     str(src),str(model),str(dest),group,str(j),mode],
                                     stdin=sp.PIPE,stdout=sp.PIPE))
        return transport(workers,group)
    finally:
        for child in workers:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdin.close()
            child.stdout.close()


def run(src,model,dest,mode):
    check(mode in ("band","narrow"))
    seed=seed_at(HERE/"band_seed.txt")
    frozen=pins()
    data=dict(seed=seed,mode=mode,pins=frozen,production=False,payment=False,simulated=True)
    timing={}
    hashes=set()
    for group in GROUPS:
        start=now()
        obj=execute(src,model,dest,group,mode)
        data[group]=analyze(dest,group,obj,mode,hashes)
        timing[group]=now()-start
        print(group,obj["arms"]["primary"],obj["meter"]["arrivals"],
              sum(x["max_total"]<0 for x in obj["members"]),flush=True)
    check(pins()==frozen)
    dump(dest/(mode+"_history.json"),data)
    dump(dest/(mode+"_time.json"),timing)


if __name__=="__main__":
    if len(sys.argv)==5:
        run(*map(Path,sys.argv[1:4]),sys.argv[4])
    else:
        worker(*map(Path,sys.argv[1:4]),sys.argv[4],int(sys.argv[5]),sys.argv[6])
