"""Reuse old delivered peer ranks and both prior students. No new training or user input."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import monitor as m
from ..student_teacher_likelihood import assess as prev

d,t,c,np,HERE,check=m.d,m.t,m.c,m.np,m.HERE,m.check
N,g,e,r=prev.N,prev.g,prev.e,prev.r
FILES=("selection.json","choose.py","life.py","monitor.cc","monitor.py","test_monitor.py",
       "replay.py","test_replay.py","../student_teacher_likelihood/device.cc",
       "../student_teacher_likelihood/device.py","../student_teacher_likelihood/assess.py",
       "../student_teacher_likelihood/results.json","../student_teacher_likelihood/rollout.json",
       "../student_teacher_pilot/price.json","../student_teacher_confirm/results.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def variants(selection):
    variants={}
    for repeats in (1,2):
        n=N//repeats
        config=selection["intervals"][str(repeats)]
        variants[f"{repeats}_static"]=(m.spec(n,m.STATIC,0),config["static"])
        for B in c.BUDGETS:
            rule=config["budgets"][str(B)]
            threshold=rule["threshold"]
            binary=m.spec(n,m.MONITOR,threshold) if threshold else m.spec(n,m.HARD,1)
            variants[f"{repeats}_watch_{B}"]=(binary,rule["watch"])
            variants[f"{repeats}_hard_{B}"]=(m.spec(n,m.HARD,B//repeats),rule["hard"])
    return variants


def decisions(variants,packet,raw):
    mark=t.start()
    ranks,tags,seed,_=prev.prev.prev.visible(raw)
    cut=r.wire.a.TRAIN
    ranks,tags=ranks[cut:],tags[cut:]
    online=json.loads((r.HERE/"rollout.json").read_bytes())
    check(sha256(tags.tobytes()).hexdigest()==online["tags"])
    keys=[r.old.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    complete=np.ones_like(tags)
    clocks=dict(input=t.elapsed(mark))
    requests={}
    with m.compiled() as (kernel,meta):
        adapter=m.v.Adapter(kernel,packet)
        for label,(cfg,_) in variants.items():
            expected=m.reference(adapter,cfg,keys)
            demands,uses=m.apply(adapter,cfg,ranks,tags,complete)
            check((demands==expected[:,None]).all() and (uses==np.where(demands==d.USE,d.USE,d.LOCAL)).all())
            requests[label]=expected
        check(sha256(requests["1_static"].tobytes()).hexdigest()==online["demand"])
        runs={name:[] for name in variants}
        order=list(variants)
        for i in range(9):
            for name in (order if i%2==0 else order[::-1]):
                mark=t.start()
                demands,uses=m.apply(adapter,variants[name][0],ranks,tags,complete)
                runs[name].append(t.elapsed(mark))
                check((demands==requests[name][:,None]).all())
        complete[::N]=0
        for label,(cfg,_) in variants.items():
            req,use=m.apply(adapter,cfg,ranks,tags,complete)
            check((use==d.LOCAL).all() and int((req>0).sum())==tags.size//N)
    clocks["timing"]=runs
    return requests,seed,clocks,meta


def uses(commands,period):
    check(period in (N,N//2) and len(commands)%N==0)
    opened=commands==d.USE
    admitted=opened.reshape(-1,N).any(axis=1)
    relevant=opened.reshape(-1,period)
    counts=relevant.sum(axis=1)
    trials=(commands==d.ASK).reshape(-1,period).sum(axis=1)
    p=np.arange(period)
    check((trials<=c.M).all() and min(trials)>0)
    check((relevant==((p>=trials[:,None])&(p<(trials+counts)[:,None]))).all())
    check(((commands==d.ASK).reshape(-1,period)==(p<trials[:,None])).all())
    return dict(openings=int((counts>0).sum()),episodes=int(admitted.sum()),periods=len(admitted),
                probe=int(trials.sum()),active=int(counts.sum()),wire=int(trials.sum()+counts.sum())*145,
                stopped=int(((counts>0)&(counts+trials<period)).sum()))


def price(theory,elapsed,fees,window):
    central=sorted(record["cpu"] for record in elapsed)[4]
    speed=Q(central,window*10**9)
    bill={}
    for name,values in theory["laws"].items():
        part=lambda key:Q(values[key][1],N*t.GRID)
        cpu=part("sent")*Q(fees["tree"])+part("active")*Q(fees["extra_choice"])+speed
        wire=part("sent")*Q(145,48)
        group=dict(cpu=str(cpu),wire=str(wire))
        if name=="hidden":
            low=Q(values["active"][0],N*t.GRID)*Q(423817,10**9)
            group.update(lower=str(low),cpu_crossing=str(low/cpu),wire_crossing=str(low/wire))
        bill[name]=group
    return dict(increment=str(speed),scenario=bill)


def score(variants,requests,body,seed,prior):
    source=json.loads((r.wire.HERE/"selection.json").read_bytes())
    check(source["choices"]==sha256(body).hexdigest())
    records=np.frombuffer(body,dtype="<u2").reshape(-1,48,4,2)[r.wire.a.TRAIN:]
    values=e.gain_table()
    limit=e.REMAINING*int(np.abs(values).max())
    results={}
    for name,key,left,right,offset in r.wire.slices():
        if name=="train":
            continue
        margins=values[np.stack([g.profiles(seed,key,j) for j in range(left,right)])]
        idx=slice(offset-r.wire.a.TRAIN,offset-r.wire.a.TRAIN+right-left)
        observed=records[idx].astype(np.int64)
        base=[]
        for col in (2,3):
            times=observed[:,:,col,0]
            rewards,_=e.evaluate(margins,times)
            base.append((rewards,times,observed[:,:,col,1]))
        def selected(label):
            where=requests[label][idx]==d.USE
            return tuple(np.where(where[:,None],v,w) for v,w in zip(*base,strict=True))
        methods={}
        for label,(config,_) in variants.items():
            commands=requests[label][idx]
            usage=uses(commands,config[2])
            detail=prev.prev.prev.group(margins,observed,commands==d.USE,base,limit)
            against=prev.prev.prev.contrast(selected(label),selected("1_static"),limit)
            result=dict(usage=usage,score=detail,against_single_static=against)
            if "_watch_" in label:
                hard=label.replace("_watch_","_hard_")
                result["against_hard"]=prev.prev.prev.contrast(selected(label),selected(hard),limit)
            methods[label]=result
        check(methods["1_static"]["score"]==prior["classes"][name]["measured"])
        results[name]=methods
    return results


def run(raw,packet,body):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==c.identity())
    settings=variants(selection)
    requests,seed,clock,meta=decisions(settings,packet,raw)
    prior=json.loads((r.HERE/"results.json").read_bytes())
    check(prior["files"]==prev.identity())
    mark=t.start()
    outcomes=score(settings,requests,body,seed,prior)
    clock["scoring"]=t.elapsed(mark)
    fees=json.loads((prev.prev.HERE/"price.json").read_bytes())
    proof=json.loads((HERE/"../student_teacher_confirm/results.json").read_bytes())
    check(Q(proof["primary"]["lower"])==Q(423817,10**9))
    windows=len(requests["1_static"])*48
    prices={}
    records={}
    for name,(cfg,diagnostic) in settings.items():
        prices[name]=price(diagnostic,clock["timing"][name],fees,windows)
        records[name]=dict(config=cfg.hex(),body=t.metadata(packet+cfg),
                           demands=sha256(requests[name].tobytes()).hexdigest())
    clock["prices"]=prices
    check(files==identity() and windows==prior["devices"])
    return dict(files=files,results=outcomes,devices=windows,settings=records,compiler=meta,
                barrier="period_cancelled"),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
