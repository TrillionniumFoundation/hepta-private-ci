"""Independent scalar decisions, all paid scores, HIA quantities, trace and malformed frames."""
from pathlib import Path
import random
import sys

from lineage_arithmetic import load
from lineage_rule import D,GRID,blocks
from lineage_source import check,digest,wire
import metro_mix as mix
import reg49_native as bridge
from nyc_update import panel


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return 1
    raise ValueError("expected refusal")


def negative(driver,heads,days):
    count=reject(bridge.pack,dict(reversed(list(heads.items()))),days)
    count+=reject(bridge.pack,heads,days[:-1])
    for i,v in enumerate([1,1,2,2,2]):
        altered=days[0][0].copy()
        altered[i]=v
        count+=reject(bridge.pack,heads,[[altered,*days[0][1:]],*days[1:]])
    data=bridge.pack(heads,days)
    count+=reject(driver.run,data,mix.ZERO[:-1])
    count+=reject(driver.run,data,[2**64]*462)
    prior=bridge.PRIOR()
    dst=bridge.OUT(*([4321]*bridge.END))
    args=[data,bridge.WIDTH,prior,462,dst,bridge.END,*driver.callbacks]
    def deny(changes):
        cmd=args.copy()
        for idx,val in changes.items():
            cmd[idx]=val
        check(driver.batch(*cmd)==0 and dst[:]==[4321]*bridge.END)
        return 1
    for pos,val in enumerate([None,bridge.WIDTH-1,None,461,None,bridge.END-1,
                               bridge.LOSS(),bridge.MASS(),bridge.QUANT()]):
        count+=deny({pos:val})
    prior[0]=576*D*D+1
    count+=deny({})
    prior[0]=0
    for j,z in ((1151,1025),(1152,192),(1655,512)):
        old=data[j]
        data[j]=z
        count+=deny({})
        data[j]=old
    for i,j in ((10,0),(0,6)):
        check(driver.meter(data,bridge.WIDTH,i,j)==bridge.INVALID)
        count+=1
    return count


def run(native,extra,lib,signature):
    keep,ratio,penalty=load(native)
    handles,mass,quant=mix.load(extra)
    check(keep and handles)
    driver=bridge.Driver(lib,signature,penalty,mass,quant)
    rng=random.Random(7946535)
    log=[]
    for k in range(36):
        heads={u:[rng.randint(0,1024) for _ in range(6)] for u in mix.SUPPORT}
        if k<3:
            heads=dict.fromkeys(mix.SUPPORT,([0]*6,[512]*6,[1024]*6)[k])
        days=[[[h,int(d%7>=5),rng.randrange(2),rng.randrange(2),rng.randrange(2)]
               for h in range(24)] for d in range(21)]
        prior=[rng.randint(0,576*D*D) for _ in GRID]
        if k==1:
            prior=[576*D*D]*461+[0]
        frame=bridge.pack(heads,days)
        paid,state,table=driver.run(frame,prior)
        ref=panel(blocks([[(heads[tuple(row[:4])],row[4]) for row in day] for day in days]))
        check(ref["trace"]==paid and all(driver.measure(frame,i,j)==z for i,j,z in paid))
        check(list(mix.advance(prior,ref))==state)
        w=mix.distribute(prior,mix.mass)
        coeff=[sum(z*GRID[j][i] for z,j in zip(w,ref["used"],strict=True)) for i in range(6)]
        check(table==mix.evaluate(heads.values(),coeff,sum(w),mix.quant))
        log.append(digest([paid,state,table]))
    return dict(cases=len(log),paid=len(log)*60,positions=len(log)*192,
                charges=len(log)*462,rejected=negative(driver,heads,days),digest=digest(log))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:4]),sys.argv[4])))
