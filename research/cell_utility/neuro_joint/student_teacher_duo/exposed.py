"""Descriptive only. Keep the previously seen four groups separate from the two new samples."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import receiver as r

HERE,m,np,t,check,prior=r.HERE,r.m,r.np,r.t,r.check,r.prior
FILES=("PLAN.md","selection.json","fit.py","receiver.py","exposed.py","test_receiver.py",
       "../student_teacher_watch/monitor.cc","../student_teacher_watch/monitor.py",
       "../student_teacher_admit/results.json","../student_teacher_admit/replay.py",
       "../student_teacher_alphabet/selection.json","../student_teacher_decide/evaluate.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def run(base,body,raw,choices):
    files=identity()
    settings=json.loads((HERE/"selection.json").read_bytes())
    history=json.loads((prior.HERE/"results.json").read_bytes())
    check(history["files"]==prior.identity())
    clock={}
    mark=t.start()
    ranks,tags,seed,_=r.group.visible(raw)
    cut=prior.archive.t.a.TRAIN
    clock["prepare"]=t.elapsed(mark)
    with m.compiled() as (kernel,meta):
        adapters,cfg,release=r.bind(kernel,base,body,settings)
        decisions,clock["usage"]=r.receive(adapters,cfg,ranks[cut:],tags[cut:])
    _,digest=r.dump(decisions)
    check(digest["admit"]==history["commands"])
    mark=t.start()
    selection=json.loads((prior.archive.HERE/"selection.json").read_bytes())
    check(selection["files"]==prior.archive.identity() and sha256(choices).hexdigest()==selection["choices"])
    data=np.frombuffer(choices,dtype="<u2").reshape(-1,48,4,2)[cut:,:,2:,:].astype(np.int64)
    table=r.e.gain_table()
    limit=r.e.REMAINING*int(np.abs(table).max())
    results={}
    for name,key,left,right,offset in prior.archive.t.slices():
        if name=="train":
            continue
        idx=slice(offset-cut,offset+right-left-cut)
        gains=table[np.stack([r.g.profiles(seed,key,j) for j in range(left,right)])]
        piece={tag:v[idx] for tag,v in decisions.items()}
        report,_=r.scores(data[idx],gains,piece,limit)
        old=history["results"][name]["record"]
        check(report["usage"]["admit"]==old["usage"])
        check(report["stats"]["admit"]==old["score"]["descriptive"])
        check(report["pairs"]["admit_local"]["delta"]==old["score"]["versus_local"]["delta"])
        results[name]=report
    clock["score"]=t.elapsed(mark)
    check(files==identity())
    return dict(files=files,compiler=meta,packet=release,masks=digest,results=results,windows=48*len(data)),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
