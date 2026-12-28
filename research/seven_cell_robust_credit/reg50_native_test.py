"""Independent scalar decisions, all paid scores, HIA quantities, trace and malformed frames."""
from pathlib import Path
import random
import sys

from lineage_arithmetic import load
from lineage_rule import blocks
from lineage_source import check,digest,wire
import metro_mix as mix
import reg50_bridge as bridge
from reg49_native import pack
import reg50_step as sparse
from nyc_update import panel


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return 1
    raise ValueError("expected refusal")


def negative(driver,heads,days):
    count=reject(pack,dict(reversed(list(heads.items()))),days)
    count+=reject(pack,heads,days[:-1])
    for i,v in enumerate([1,1,2,2,2]):
        altered=days[0][0].copy()
        altered[i]=v
        count+=reject(pack,heads,[[altered,*days[0][1:]],*days[1:]])
    data=pack(heads,days)
    count+=reject(driver.run,data,[[1]*21]*4)
    count+=reject(driver.run,data,[[0]*20])
    count+=reject(driver.run,data,[[216*1024**2+1]*21])
    prior=bridge.HISTORY()
    dst=bridge.OUTPUT(*([4321]*bridge.SIZE))
    args=[data,bridge.WIDTH,prior,64,dst,bridge.SIZE,*driver.callbacks]
    def deny(changes):
        cmd=args.copy()
        for idx,val in changes.items():
            cmd[idx]=val
        check(driver.fn(*cmd)==0 and dst[:]==[4321]*bridge.SIZE)
        return 1
    for pos,val in enumerate([None,bridge.WIDTH-1,None,63,None,bridge.SIZE-1,
                               bridge.LOSS(),bridge.QUANT(),bridge.QUANT()]):
        count+=deny({pos:val})
    prior[0]=4
    count+=deny({})
    prior[0]=0
    prior[22]=1
    count+=deny({})
    prior[22]=0
    for j,z in ((1151,1025),(1152,192),(1655,512)):
        old=data[j]
        data[j]=z
        count+=deny({})
        data[j]=old
    for i,j in ((10,0),(0,6)):
        check(driver.external(data,bridge.WIDTH,i,j)==bridge.INVALID)
        count+=1
    return count


def run(native,extra,lib,signature):
    keep,ratio,penalty=load(native)
    handles,step,quant=sparse.load(extra)
    check(keep and handles)
    driver=bridge.Driver(lib,signature,(penalty,step,quant))
    rng=random.Random(7946535)
    log=[]
    hist=[]
    for k in range(60):
        heads={u:[rng.randint(0,1024) for _ in range(6)] for u in mix.SUPPORT}
        if k<3:
            heads=dict.fromkeys(mix.SUPPORT,([0]*6,[512]*6,[1024]*6)[k])
        days=[[[h,int(d%7>=5),rng.randrange(2),rng.randrange(2),rng.randrange(2)]
               for h in range(24)] for d in range(21)]
        frame=pack(heads,days)
        paid,last,pick,table=driver.run(frame,hist)
        ref=panel(blocks([[(heads[tuple(row[:4])],row[4]) for row in day] for day in days]))
        check(ref["trace"]==paid and all(driver.measure(frame,i,j)==z for i,j,z in paid))
        result=sparse.paid(blocks([[(heads[tuple(row[:4])],row[4]) for row in day] for day in days]),paid)
        check(last==list(result))
        q=sparse.select(sparse.merge(last,hist,False),ref["used"].tolist())
        check(pick==[q["j"],q["x"],q["endpoint"]])
        check(table==mix.evaluate(heads.values(),q["b"],462*1024,mix.quant))
        hist.append(last)
        if len(hist)==4:
            hist=[]
        log.append(digest([paid,last,pick,table]))
    return dict(cases=len(log),paid=len(log)*60,positions=len(log)*192,
                moments=len(log)*21,rejected=negative(driver,heads,days),digest=digest(log))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:4]),sys.argv[4])))
