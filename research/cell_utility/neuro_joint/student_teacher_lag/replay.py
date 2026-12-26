"""Causal delayed requests and replay on the public old blocks, including the drift controls."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import model as m
from . import device as d
from ..student_teacher_reuse import replay as old

b,np,r,t,check,HERE=m.b,d.np,d.d.r,m.t,m.check,m.HERE
N=64
FILES=("PLAN.md","model.py","selection.json","device.py","device.cc","test_device.py","replay.py","test_replay.py",
       "../student_teacher_ambiguous/device.cc","../student_teacher_ambiguous/results.json",
       "../student_teacher_ambiguous/selection.json","../student_teacher_reuse/results.json",
       "../student_teacher_reuse/replay.py","../student_teacher_pilot/price.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def settings(fit):
    check(fit["files"]==m.identity() and fit["pressure"]==m.Q0)
    source=b.read("ambiguous","selection")["levels"][str(m.Q0)]
    initial=source["tiers"]["adaptive"]["pick"]["rule"]
    out={}
    for key,z in fit["levels"].items():
        lag=int(key)
        if not z["cap"]:
            continue
        parts=initial[:z["timeout"]]
        out["delay"+key]=d.config(parts,z["cap"],lag)
        if lag==1:
            check(z["eligible"])
            out["short"]=d.config(parts,source["cap"],0)
            out["immediate"]=d.config(parts,z["cap"],0)
    return out


def masks(model,opts,peers,tags):
    ids=[r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    posts={}
    clocks={key:[] for key in opts}
    ready=np.ones_like(tags)
    for tag,cfg in opts.items():
        need,use=d.apply(model,cfg,peers,tags,ready)
        reference=d.reference(model,cfg,ids)
        check((need==reference[:,None]).all() and (use==np.where(need==2,2,0)).all())
        posts[tag]=reference
        # Unknown reports on every unpaid frame cannot change the trajectory.
        masked=(need==0)
        silent=peers.copy()
        silent[masked]=65535
        zero,again=d.apply(model,cfg,silent,tags,ready)
        check((zero==need).all() and (again==use).all())
    for j in range(9):
        for tag in (opts if j%2==0 else reversed(opts)):
            start=t.start()
            need,use=d.apply(model,opts[tag],peers,tags,ready)
            clocks[tag].append(t.elapsed(start))
            check((need==posts[tag][:,None]).all())
    failures={}
    for key,path in posts.items():
        if not opts[key][-1]:
            continue
        ready.fill(1)
        missing=path==5
        ready[missing]=0
        need,use=d.apply(model,opts[key],peers,tags,ready)
        check((use==0).all())
        failures[key]=int((need[:,0]==5).sum())
        check(failures[key]==int(missing.sum())//opts[key][-1])
    return posts,clocks,failures


def usage(mask):
    check(np.isin(mask,[0,1,2,3,4,5]).all())
    meta=r.prior.legacy.uses(np.where(mask>=3,1,mask),N)
    return dict(**meta,pilot=int((mask==1).sum()),first=int((mask==3).sum()),
                second=int((mask==4).sum()),wait=int((mask==5).sum()))


def detail(outcome,path):
    body=old.summarize(outcome,path)
    return dict(**body,usage=usage(path))


def delta(scores,left,right):
    change=scores*((left==2).astype(np.int64)-(right==2).astype(np.int64))[:,None]
    return dict(mean=r.e.average(change),up=int((change>0).sum()),down=int((change<0).sum()),
                low=str(b.Q(int(change.min()),r.e.UNIT)),opportunity=int((left==2).sum()-(right==2).sum()),
                bytes=int(((left>0).sum()-(right>0).sum())*145))


def repeated(ids,scores,predict):
    result={}
    for size in old.LENGTHS:
        subset=old.blocks(ids,size)
        result[size]=detail(scores[subset],predict(subset))
    return result


def run(base,packet,raw,choices):
    files=identity()
    fit=json.loads((HERE/"selection.json").read_bytes())
    baseline=b.read("reuse","results")
    check(baseline["files"]==old.identity())
    previous=b.read("ambiguous","results")
    opts=settings(fit)
    cut=r.prior.archive.t.a.TRAIN
    peers,tags,seed,_=r.group.visible(raw)
    peers,tags=peers[cut:],tags[cut:]
    clock={}
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
        device=adapters["duo"]
        plans,clock["controls"],failures=masks(device,opts,peers,tags)
        digests={key:sha256(msg.tobytes()).hexdigest() for key,msg in plans.items()}
        check(digests["delay0"]==previous["masks"][b.MAIN])
        values,index=old.read_scores(choices,seed,cut)
        fees=b.read("pilot","price")
        def predict(ids):
            out,active=d.apply(device,opts["delay1"],peers[ids],tags[ids],np.ones_like(tags[ids]))
            oracle=d.reference(device,opts["delay1"],
                         [r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags[ids]])
            check((out==oracle[:,None]).all() and (active==np.where(out==2,2,0)).all())
            return oracle
        prices={}
        records={}
        for name,ids in index.items():
            stats={key:detail(values[ids],path[ids]) for key,path in plans.items()}
            check(stats["delay0"]["mean"]==baseline["repeat"][name]["1"]["all"]["mean"])
            difference={}
            for current,other in (("short","delay0"),("immediate","short"),("delay1","immediate"),
                                  ("delay1","delay0")):
                difference[current+"_"+other]=delta(values[ids],plans[current][ids],plans[other][ids])
            wait=difference["delay1_immediate"]
            check(wait["bytes"]==145*(wait["opportunity"]+stats["delay1"]["usage"]["wait"]))
            records[name]=dict(results=stats,deltas=difference,repeat=repeated(ids,values,predict))
            prices[name]=old.src.old.price({k:z["usage"] for k,z in stats.items()},
                                           clock["controls"],fees,48*len(values))
        changes={}
        for first in old.MAJOR:
            for second in old.OTHER:
                group={}
                for segment in old.CUT:
                    ids=old.combine(index[first],index[second],segment)
                    path=predict(ids)
                    group[segment]=old.section(path,values[ids],segment,N)
                changes[first+"_to_"+second]=group
    clock["prices"]=prices
    check(files==identity())
    return dict(files=files,compiler=meta,packet=t.metadata(packet+opts["delay1"]),masks=digests,
                records=records,drift=changes,dropped_waits=failures,windows=48*len(values)),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
