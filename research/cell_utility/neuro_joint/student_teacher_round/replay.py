"""Native histograms, individual increments, aggregate results and disclosed windows."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import device as d
from ..student_teacher_ratio import replay as first

HERE,np,t,check=d.HERE,d.np,d.t,d.check
audit=d.p.c.a
prior=first.prior
ARCHIVE="31b054ad8bc8c8c9347144e1299cf05724125cf394a6de79a4571b94d9fbf821"
FILES=("price.json","device.py","receiver.cc","test_device.py","replay.py","test_replay.py",
       "../student_teacher_ratio/replay.py","../student_teacher_ratio/receiver.cc",
       "../student_teacher_survey/device.py","../student_teacher_survey/replay.py",
       "../student_teacher_survey/receiver.cc","../student_teacher_slope/device.cc",
       "../student_teacher_likelihood/device.cc","../student_teacher_duo/selection.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def batches(length,n):
    check(n>=1 and length>=1)
    for offset in range(0,length*length,n):
        items=np.arange(offset,offset+n)
        valid=int(np.sum(items<length*length))
        left,right=np.divmod(np.minimum(items,length*length-1),length)
        yield left,right,valid


def every(dll,packet,table,keys,states,values,cost):
    key=(4096,4096,0)
    wire=table[key]
    thresholds=cost["records"]["4096"]["application"]["4096"]["0"]["cuts"]
    ordered=sorted(keys)
    fields=np.asarray([keys[k] for k in ordered],dtype=np.uint16)
    choices=np.asarray([states[k] for k in ordered],dtype=np.int64)
    scores=np.asarray(values,dtype=np.int32).reshape(8,8)
    digest=sha256()
    cases=rows=0
    for a,b,valid in batches(len(ordered),4096):
        both=fields[np.column_stack((a,b)).reshape(-1)]
        data=d.old.observation(both[:,0],both[:,1])
        native=d.terms(dll,packet,wire,data)
        expect=scores[choices[a],choices[b]]
        check(np.array_equal(native,expect))
        count=int(expect.sum(dtype=np.int64))
        result=d.old.recommend(dll,packet,table,key,wire,data,0,True)
        check(result==(prior.lookup(count,thresholds),count))
        digest.update(native[:valid].astype("<i4").tobytes())
        cases+=valid
        rows+=1
    check(cases==len(ordered)**2)
    return dict(pairs=cases,blocks=rows,padding=rows*4096-cases,digest=digest.hexdigest())


def copied(dll,packet,table,keys,states,values,cost,n,laws):
    key=(n,4096,0)
    controls=table[key]
    thresholds=cost["records"][str(n)]["application"]["4096"]["0"]["cuts"]
    reps={states[k]:keys[k] for k in keys}
    check(len(reps)==8)
    counts=Counter()
    selected=0
    event,weights=laws["hidden_hidden"]
    check(not event and min(weights)>0)
    for i,value in enumerate(values):
        row=[reps[i//8],reps[i%8]]*n
        data=d.old.observation(*zip(*row,strict=True))
        outcome,points=d.old.recommend(dll,packet,table,key,controls,data,0,True)
        check((outcome,points)==(prior.lookup(n*value,thresholds),n*value))
        counts[outcome]+=1
        if outcome:
            selected+=weights[i]
    probability=audit.Q(selected,audit.a.T**2)-2*audit.a.E
    lower=int(probability*audit.v.R)
    check(lower==audit.repeat(laws,values,n,min(thresholds))["hidden_hidden"])
    return dict(cases=dict(counts),grid=audit.v.R,lower=lower)


def run(packet,archive,raw):
    stamp=t.start()
    files=identity()
    check(sha256(packet).hexdigest()==d.p.read("../student_teacher_duo/selection")["packet"]["digest"])
    check(sha256(archive).hexdigest()==ARCHIVE)
    prices=d.p.read("price")
    check(prices["files"]==d.p.identity())
    first_row=prior.old.r.prior.archive.t.a.TRAIN
    ranks,tags,_,_=prior.old.r.group.visible(archive)
    laws=audit.v.joint_laws(raw,packet)
    outputs={}
    intervals={}
    with d.compiled() as (dll,meta):
        reverse,keys=prior.reverse(dll,packet)
        for model,payload in d.p.choices(prices["files"]):
            start=t.start()
            step,values=model["step"],model["score"]
            cfg=prices["results"][str(step)]
            check((cfg["id"],cfg["n"])==d.p.VERSIONS[step])
            controls=cfg["options"]
            tables={key:d.roster(q,payload,step) for key,q in controls.items()}
            states=first.classify(keys,first.edges(payload,values))
            corners,timing=first.corners(dll,packet,tables,keys,states,values,controls)
            table,invoice=tables["166"],controls["166"]
            exact=every(dll,packet,table,keys,states,values,invoice)
            repeat=copied(dll,packet,table,keys,states,values,invoice,cfg["n"],laws)
            old=first.archive(dll,packet,table,ranks[first_row:],tags[first_row:],reverse,states,values,invoice)
            outputs[step]=dict(corners=corners,exposed=old,terms=exact,copied=repeat)
            intervals[step]=dict(total=t.elapsed(start),timed=timing)
    check(files==identity() and prices["files"]==d.p.identity())
    return dict(archive=ARCHIVE,files=files,compiler=meta,results=outputs),dict(
        total=t.elapsed(stamp),steps=intervals,batch=8)


if __name__=="__main__":
    record,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
