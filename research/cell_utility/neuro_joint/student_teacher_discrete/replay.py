"""Replay the certified deterministic schedule with exactly the previous observation interface."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import refine as train
from ..student_teacher_adaptive import replay as previous

HERE,r,t,check,np=train.HERE,previous.r,previous.t,previous.check,previous.np
old,d=previous.old,previous.d
FILES=("PLAN.md","selection.json","replay.py","refine.py","split.py",
       "../student_teacher_adaptive/results.json","../student_teacher_adaptive/replay.py",
       "../student_teacher_adaptive/device.cc","../student_teacher_adaptive/device.py",
       "../student_teacher_recheck/results.json","../student_teacher_pilot/price.json",
       "../student_teacher_duo/exposed.json","../student_teacher_alphabet/selection.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def setup():
    source=json.loads((previous.HERE/"selection.json").read_bytes())
    opts=previous.configs(source)
    current=json.loads((HERE/"selection.json").read_bytes())
    check(current["files"]==train.identity() and current["proof"])
    best=current["best"]
    check(best["feasible"] and current["sensitivity"][str(train.B.Q0)]["pass_both"])
    rule=best["rule"]
    check(len(rule)==len(source["selected"]["rule"]))
    check(all(train.B.NOW<z<train.B.NO for z in rule))
    opts["initial"]=opts["check"]
    opts["check"]=d.spec(train.B.K,rule,train.B.CAP)
    opts["hard"]=d.spec(train.B.K,rule,8,True)
    return opts


def run(base,body,raw,choices):
    files=identity()
    history=json.loads((previous.HERE/"results.json").read_bytes())
    check(history["files"]==previous.identity())
    baseline=json.loads((r.HERE/"exposed.json").read_bytes())
    opts=setup()
    mark=t.start()
    ranks,tags,seed,_=r.group.visible(raw)
    cut=r.prior.archive.t.a.TRAIN
    clock=dict(prepare=t.elapsed(mark))
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,body,json.loads((r.HERE/"selection.json").read_bytes()))
        masks,clock["controls"]=previous.receive(adapters["duo"],opts,ranks[cut:],tags[cut:])
    hashes={name:sha256(row.tobytes()).hexdigest() for name,row in masks.items()}
    aliases={key:key for key in ("duo","direct","fixed","delay","unverified")}
    aliases["initial"]="check"
    check(all(hashes[key]==history["masks"][alias] for key,alias in aliases.items()))
    stamp=t.start()
    fees=json.loads((HERE/"../student_teacher_pilot/price.json").read_bytes())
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
        for tag,alias in aliases.items():
            prev=history["results"][name]
            check(report["pairs"][tag+"_local"]==prev["pairs"][alias+"_local"])
            check(report["usage"][tag]==prev["usage"][alias])
        clock["prices"][name]=old.price(report["usage"],clock["controls"],fees,48*len(data))
        results[name]=report
    clock["score"]=t.elapsed(stamp)
    check(files==identity())
    return dict(files=files,compiler=meta,packet=t.metadata(body+opts["check"]),grid=train.G,
                options={k:v.hex() for k,v in opts.items()},masks=hashes,results=results,windows=48*len(data),
                incomplete_verifications=int((masks["check"]==3).sum())),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
