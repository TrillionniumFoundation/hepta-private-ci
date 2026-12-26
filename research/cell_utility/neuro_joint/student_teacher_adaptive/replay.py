"""The frozen first-hit table on the previously seen H, O, I, S paths only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import device as d
from . import fit as f
from ..student_teacher_recheck import replay as old

HERE,r,t,check,np=f.HERE,d.r,d.t,d.check,d.np
FILES=("PLAN.md","fit.py","selection.json","device.cc","device.py","test_device.py","replay.py",
       "../student_teacher_recheck/results.json","../student_teacher_recheck/replay.py",
       "../student_teacher_recheck/selection.json","../student_teacher_pilot/price.json",
       "../student_teacher_duo/exposed.json","../student_teacher_duo/receiver.py",
       "../student_teacher_alphabet/selection.json","../student_teacher_decide/evaluate.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def configs(selection):
    check(selection["files"]==f.identity())
    winner=selection["selected"]
    check(winner["feasible"] and selection["sensitivity"][str(f.Q0)]["pass_both"])
    rule=winner["rule"]
    check(all(f.b.NOW<h<f.b.NO for h in rule))
    cap=f.b.CAP
    n=len(rule)
    spec=lambda steps,width=cap,hard=False:d.spec(f.b.K,steps,width,hard)
    return dict(duo=spec([f.b.NOW]*16,571),direct=spec(selection["controls"]["direct"]["rule"]),
                fixed=spec(selection["controls"]["check"]["rule"]),unverified=spec([f.b.NOW]*n),
                delay=spec([-2*f.b.K]*n),check=spec(rule),hard=spec(rule,8,True))


def receive(model,opts,ranks,tags):
    check(ranks.shape==tags.shape and len(ranks)%64==0 and tags.shape[1]==48)
    ids=[r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    commands={}
    clocks={k:[] for k in opts}
    complete=np.ones_like(tags)
    for name,setting in opts.items():
        needs,actions=d.apply(model,setting,ranks,tags,complete)
        expected=d.reference(model,setting,ids)
        check((needs==expected[:,None]).all() and (actions==np.where(needs==2,2,0)).all())
        commands[name]=expected
    for j in range(9):
        for name in (opts if j%2==0 else reversed(opts)):
            start=t.start()
            needs,actions=d.apply(model,opts[name],ranks,tags,complete)
            clocks[name].append(t.elapsed(start))
            check((needs==commands[name][:,None]).all())
    missing=commands["check"]==3
    complete[missing]=0
    needs,actions=d.apply(model,opts["check"],ranks,tags,complete)
    check((actions==0).all())
    check((needs==np.where(commands["check"]==2,0,commands["check"])[:,None]).all())
    return commands,clocks


def run(base,body,raw,choices):
    files=identity()
    history=json.loads((old.HERE/"results.json").read_bytes())
    check(history["files"]==old.identity())
    baseline=json.loads((r.HERE/"exposed.json").read_bytes())
    options=configs(json.loads((HERE/"selection.json").read_bytes()))
    mark=t.start()
    ranks,tags,seed,_=r.group.visible(raw)
    cut=r.prior.archive.t.a.TRAIN
    clock=dict(prepare=t.elapsed(mark))
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,body,json.loads((r.HERE/"selection.json").read_bytes()))
        masks,clock["controls"]=receive(adapters["duo"],options,ranks[cut:],tags[cut:])
    digests={name:sha256(row.tobytes()).hexdigest() for name,row in masks.items()}
    check(digests["fixed"]==history["masks"]["check"])
    check(all(digests[tag]==history["masks"][tag] for tag in ("duo","direct")))
    stamp=t.start()
    prices=json.loads((HERE/"../student_teacher_pilot/price.json").read_bytes())
    selection=json.loads((r.prior.archive.HERE/"selection.json").read_bytes())
    check(selection["files"]==r.prior.archive.identity() and sha256(choices).hexdigest()==selection["choices"])
    data=np.frombuffer(choices,dtype="<u2").reshape(-1,48,4,2)[cut:,:,2:,:].astype(np.int64)
    check(len(data)==len(masks["check"])==6656)
    values=r.e.gain_table()
    limit=r.e.REMAINING*int(np.abs(values).max())
    results={}
    clock["prices"]={}
    for name,key,left,right,offset in r.prior.archive.t.slices():
        if name=="train":
            continue
        idx=slice(offset-cut,offset+right-left-cut)
        gains=values[np.stack([r.g.profiles(seed,key,j) for j in range(left,right)])]
        piece={tag:v[idx] for tag,v in masks.items()}
        report=old.totals(data[idx],gains,piece,limit,baseline["results"][name])
        for tag,alias in (("duo","duo"),("fixed","check"),("direct","direct")):
            prev=history["results"][name]
            check(report["pairs"][tag+"_local"]==prev["pairs"][alias+"_local"])
            check(report["usage"][tag]==prev["usage"][alias])
        clock["prices"][name]=old.price(report["usage"],clock["controls"],prices,48*len(data))
        results[name]=report
    clock["score"]=t.elapsed(stamp)
    check(files==identity())
    return dict(files=files,compiler=meta,packet=t.metadata(body+options["check"]),grid=f.G,
                options={k:v.hex() for k,v in options.items()},masks=digests,results=results,windows=48*len(data),
                incomplete_verifications=int((masks["check"]==3).sum())),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
