"""Paired public replay of the three selected widths on the already exposed simulator archive."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import fit
from ..student_teacher_recovery import replay as prior

r,d,lag,b,t,old,np,check,HERE=prior.r,prior.d,prior.lag,prior.b,prior.t,prior.old,prior.np,prior.check,fit.HERE
FILES=("PLAN.md","fit.py","selection.json","audit.json","replay.py","test_replay.py",
       "../student_teacher_recovery/results.json","../student_teacher_recovery/replay.py",
       "../student_teacher_recovery/device.cc","../student_teacher_recovery/device.py")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def settings(report):
    check(not report["uncertain"])
    opts={}
    for key,data in report["tables"].items():
        name=data["ranks"]["combined"]["main"]
        item=data["picks"][name]
        check(item["mode"]=="retired" and item["m1"]+item["m2"]<=10)
        args=item["first"],item["life"]["cap"]
        opts[key]=d.config(*args,item["mode"],item["second"])
        opts["initial-"+key]=d.config(*args)
    return opts


def run(base,packet,raw,choices):
    files=identity()
    model=json.loads((HERE/"selection.json").read_bytes())
    audit=json.loads((HERE/"audit.json").read_bytes())
    check(audit["selection"]==files["selection.json"] and model["files"]==fit.identity())
    anchor=b.read("recovery","results")
    check(anchor["files"]==prior.identity())
    opts=settings(model)
    cut=r.prior.archive.t.a.TRAIN
    peers,tags,seed,_=r.group.visible(raw)
    peers,tags=peers[cut:],tags[cut:]
    all_ids=np.arange(len(tags))
    codes=np.array([r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags])
    with d.compiled() as (kernel,meta):
        devices,_,_=r.bind(kernel,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
        device=devices["duo"]
        def predict(ids,subset):
            outputs={}
            ranks,own=peers[ids],tags[ids]
            valid=np.ones_like(own)
            for name in subset:
                cfg=opts[name]
                req,act=d.apply(device,cfg,ranks,own,valid)
                ref=d.reference(device,cfg,codes[ids])
                check((req==ref[:,None]).all() and (act==np.where(req==2,2,0)).all())
                outputs[name]=ref
            return outputs
        predictions=predict(all_ids,opts)
        masks={name:sha256(p.tobytes()).hexdigest() for name,p in predictions.items()}
        check(masks["binned"]==anchor["masks"][anchor["main"][0]])
        times={name:[] for name in opts}
        valid=np.ones_like(tags)
        for i in range(9):
            for name in (opts if i%2==0 else reversed(opts)):
                now=t.start()
                req,_=d.apply(device,opts[name],peers,tags,valid)
                times[name].append(t.elapsed(now))
                check((req==predictions[name][:,None]).all())
        scores,index=old.read_scores(choices,seed,cut)
        ledger={}
        results={}
        fees=b.read("pilot","price")
        for name,ids in index.items():
            paths={tag:entry[ids] for tag,entry in predictions.items()}
            records={tag:prior.stats(scores[ids],v) for tag,v in paths.items()}
            check(records["binned"]==anchor["results"][name]["records"][anchor["main"][0]])
            comparisons={}
            for tag in fit.TAGS:
                comparisons[tag]={ref:lag.delta(scores[ids],paths[tag],paths[ref])
                                  for ref in ("binned","initial-"+tag)}
            results[name]=dict(records=records,paired=comparisons)
            ledger[name]=old.src.old.price({k:v["usage"] for k,v in records.items()},times,fees,len(tags)*48)
        changes={}
        for good in old.MAJOR:
            for bad in old.OTHER:
                for initial,after in ((bad,good),(good,bad)):
                    pieces={}
                    for tick in old.CUT:
                        ids=old.combine(index[initial],index[after],tick)
                        paths=predict(ids,("binned","exact","initial-exact"))
                        marks={}
                        for tag,vec in paths.items():
                            known=predictions[tag][index[initial][:len(ids)]].reshape(-1,64)[:,:tick+1]
                            check((known==vec.reshape(-1,64)[:,:tick+1]).all())
                            marks[tag]=old.section(vec,scores[ids],tick,64)
                        pieces[tick]=marks
                    changes[initial+"_to_"+after]=pieces
    check(files==identity())
    return dict(files=files,compiler=meta,masks=masks,record=results,drift=changes,
                packet=t.metadata(packet+opts["exact"])),dict(times=times,prices=ledger)


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
