"""Replay recovered, matched no-retry, and one-attempt policies on exposed synthetic blocks."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import fit as train
from . import device as d
from ..student_teacher_lag import replay as lag

np,b,t,old,r,check,HERE=d.np,lag.b,lag.t,lag.old,lag.r,lag.check,train.HERE
BASE="delay1"
N=64
FILES=("PLAN.md","model.py","fit.py","selection.json","device.cc","device.py","test_device.py",
       "replay.py","test_replay.py","../student_teacher_lag/selection.json","../student_teacher_lag/device.cc",
       "../student_teacher_lag/device.py","../student_teacher_lag/replay.py","../student_teacher_lag/results.json",
       "../student_teacher_reuse/replay.py","../student_teacher_ambiguous/selection.json",
       "../student_teacher_pilot/price.json","../student_teacher_likelihood/device.cc")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def options(selection):
    check(selection["files"]==train.identity())
    rule=b.read("ambiguous","selection")["levels"][str(train.r.Q0)]["tiers"]["adaptive"]["pick"]["rule"]
    controls={BASE:d.config(rule[:13],477)}
    paired={}
    for name,item in selection["picks"].items():
        first,width=item["first"],item["life"]["cap"]
        standby=d.config(first,width)
        against="initial-"+name
        controls[against]=standby
        controls[name]=d.config(first,width,item["mode"],item["second"])
        paired[name]=against
    return controls,paired


def accounting(data):
    check(len(data)%64==0 and np.isin(data,list(range(6))).all())
    path=data.reshape(-1,64)
    sent=path>0
    active=path==2
    charged=sent&~active
    check(int(charged.sum(axis=1).max())<=16)
    attempts=path[:,32]==1
    opened=path==5
    check((path[:,0]==1).all() and not opened[:,-1].any())
    next_use=active[:,1:]&~active[:,:-1]
    check((next_use==opened[:,:-1]).all())
    both=int((opened.sum(axis=1)==2).sum())
    check((opened.sum(axis=1)<=2).all() and int(attempts.sum())>=both)
    restarted=np.zeros_like(sent)
    restarted[attempts,32:]=True
    return dict(periods=len(path),pilot=int((path==1).sum()),first=int((path==3).sum()),
                second=int((path==4).sum()),wait=int(opened.sum()),probe=int(charged.sum()),
                active=int(active.sum()),wire=145*int(sent.sum()),openings=int(opened.sum()),
                periods_open=int(opened.any(axis=1).sum()),double=both,retry=int(attempts.sum()),
                retry_open=int((opened&restarted).sum()),retry_charge=int((charged&restarted).sum()),
                retry_active=int((active&restarted).sum()),retry_wire=145*int((sent&restarted).sum()))


def stats(scores,path):
    detail=old.summarize(scores,path)
    usage=accounting(path)
    check(detail["opened"]==usage["periods_open"])
    return dict(**detail,usage=usage)


def contrasts(scores,plans,paired):
    output={}
    for tag,other in paired.items():
        current,first=plans[tag],plans[other]
        added=lag.delta(scores,current,first)
        bill=accounting(current)
        check(added["bytes"]==bill["retry_wire"] and added["opportunity"]==bill["retry_active"])
        check(((current==2)|(first!=2)).all())
        output[tag]=dict(initial=added,base=lag.delta(scores,current,plans[BASE]))
    return output


def run(base,packet,raw,choices):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    baseline=b.read("lag","results")
    opts,paired=options(selection)
    main=[selection["ranks"][group]["main"] for group in ("retired","unopened")]
    check(all(k in paired for k in main))
    cut=r.prior.archive.t.a.TRAIN
    peers,tags,seed,_=r.group.visible(raw)
    peers,tags=peers[cut:],tags[cut:]
    codes=np.array([r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags])
    all_ids=np.arange(len(tags))
    clocks={tag:[] for tag in opts}
    with d.compiled() as (kernel,meta):
        models,_,_=r.bind(kernel,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
        device=models["duo"]
        def collect(ids,subset,silence=False):
            ranks,own=peers[ids],tags[ids]
            ready=np.ones_like(own)
            out={}
            for tag in subset:
                cfg=opts[tag]
                path,use=d.apply(device,cfg,ranks,own,ready)
                check((use==np.where(path==2,2,0)).all())
                ref=d.reference(device,cfg,codes[ids])
                check((path==ref[:,None]).all())
                if silence:
                    absent=path==0
                    none,empty=ranks.copy(),own.copy()
                    none[absent]=65535
                    empty[absent]=255
                    trial,applied=d.apply(device,cfg,none,empty,(~absent).astype(np.uint8))
                    check((trial==path).all() and (applied==use).all())
                out[tag]=ref
            return out
        plans=collect(all_ids,opts,True)
        digests={tag:sha256(path.tobytes()).hexdigest() for tag,path in plans.items()}
        check(baseline["masks"][BASE]==digests[BASE])
        ready=np.ones_like(tags)
        for i in range(9):
            for tag in (opts if i%2==0 else reversed(opts)):
                tick=t.start()
                needs,use=d.apply(device,opts[tag],peers,tags,ready)
                clocks[tag].append(t.elapsed(tick))
                check((needs==plans[tag][:,None]).all())
        missing={}
        for k in main:
            missing[k]={}
            for stage in (1,2,3,4,5):
                mask=plans[k]==stage
                ready.fill(1)
                ready[mask]=0
                path,use=d.apply(device,opts[k],peers,tags,ready)
                before=np.cumsum(mask.reshape(-1,64),axis=1).ravel()-mask
                visible=np.where(before==0,plans[k],0)
                actions=np.where((visible==2)&~mask,2,0)
                check((path==visible[:,None]).all() and (use==actions[:,None]).all())
                missing[k][stage]=int(((before==0)&mask).sum())
        values,index=old.read_scores(choices,seed,cut)
        results={}
        prices={}
        fees=b.read("pilot","price")
        for name,ids in index.items():
            current={tag:vec[ids] for tag,vec in plans.items()}
            rawstats={tag:stats(values[ids],vec) for tag,vec in current.items()}
            check(rawstats[BASE]["mean"]==baseline["records"][name]["results"][BASE]["mean"])
            compare=contrasts(values[ids],current,paired)
            results[name]=dict(records=rawstats,paired=compare)
            prices[name]=old.src.old.price({k:z["usage"] for k,z in rawstats.items()},
                                           clocks,fees,48*len(tags))
        relevant=[BASE,*main,*(paired[k] for k in main)]
        drift={}
        for good in old.MAJOR:
            for bad in old.OTHER:
                for source,target in ((good,bad),(bad,good)):
                    changes={}
                    for cut in old.CUT:
                        ids=old.combine(index[source],index[target],cut)
                        path=collect(ids,relevant)
                        suffix={}
                        for tag,vec in path.items():
                            prefix=plans[tag][index[source][:len(ids)]].reshape(-1,N)[:,:cut+1]
                            check((vec.reshape(-1,N)[:,:cut+1]==prefix).all())
                            after=old.section(vec,values[ids],cut,N)
                            before=old.section(vec,values[ids],0,cut)
                            bill=accounting(vec)
                            check(after["wire"]+before["wire"]==bill["wire"])
                            suffix[tag]=dict(after=after,before=before,usage=bill)
                        comparisons=contrasts(values[ids],path,{k:paired[k] for k in main})
                        changes[cut]=dict(schedules=suffix,paired=comparisons)
                    drift[source+"_to_"+target]=changes
    check(identity()==files)
    packets={key:t.metadata(packet+spec) for key,spec in opts.items()}
    return dict(files=files,masks=digests,compiler=meta,windows=48*len(tags),packets=packets,
                main=main,missing=missing,results=results,drift=drift),dict(controls=clocks,prices=prices)


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
