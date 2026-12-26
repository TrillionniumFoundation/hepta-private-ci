"""Lock all simulated paths, reports, requested roles and marginal arms before scoring."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import draw as d
from ..student_teacher_streaming import bridge as live

HERE,np,t,check=d.HERE,d.np,d.t,d.check
TAGS=(0,75,90)
SPEC=(d.HISTORY,d.FUTURE,0)
FILES=("__init__.py","PLAN.md","draw.py","test_draw.py","select.py","test_select.py","score.py","test_score.py",
       "audit.py","test_audit.py","../student_teacher_paired/draw.py","../student_teacher_paired/score.py",
       "../student_teacher_paired/audit.py","../student_teacher_ratio/fit.json","../student_teacher_round/polish.json",
       "../student_teacher_exchange/projection.json","../student_teacher_exchange/generate.cc",
       "../student_teacher_exchange/generator.py","../student_teacher_suffixbound/price.json",
       "../student_teacher_streaming/bridge.py","../student_teacher_streaming/stream.cc",
       "../student_teacher_streaming/rebuild.py","../student_teacher_streaming/rranks.json",
       "../student_teacher_streaming/rtable.json","../student_teacher_rollin/device.py",
       "../student_teacher_rollin/receiver.cc","../student_teacher_alphabet/fit.py",
       "../student_teacher_invariance/tables.py","../student_teacher_invariance/tables.json",
       "../student_teacher_duo/selection.json","../student_teacher_pilot/price.json",
       "../student_teacher_slope/device.cc","../student_teacher_tilt/constants.json",
       "../student_teacher_response/policy.py","../student_teacher_stopping/policy.py")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def codes(model,own):
    # Independent full-board aggregation for validation only.
    full=d.d.ranks([(own<j).sum(axis=1) for j in (1,2,3)],48)
    terms=np.frombuffer(model.packet,dtype="<i2",count=20825)
    cuts=np.frombuffer(model.body,dtype="<u2",count=7)
    states=np.searchsorted(cuts,1070+terms[full],side="left").reshape(-1,2)
    return 8*states[:,0]+states[:,1]


def calibration(model,peer,own):
    check(peer.shape==own.shape==(2*d.HISTORY,48))
    check(SPEC==(1625,4096,0))
    now=t.start()
    inputs=[live.old.prior.observation(peer[:,i],own[:,i]) for i in range(48)]
    permit=live.old.Grant(True,True,True,True,0)
    wire=model.tables["166"][SPEC]
    tag,result=live.old.admit(model,SPEC,wire,inputs,permit)
    chosen=live.old.route(tag,permit,SPEC[1])
    clock=t.elapsed(now)
    indices=codes(model,own)
    total=int(np.asarray(model.score,dtype=np.int64)[indices].sum())
    check(total==result and tag==chosen==(90 if total>=16705 else 75 if total>=2061 else 0))
    check(live.old.g.HEADER.unpack(wire[:24])[-2:]==(2061,16705))
    return dict(tag=tag,total=total,classes=np.bincount(indices,minlength=64).tolist(),
                config=sha256(wire).hexdigest()),clock


def generator(cc):
    expected=json.loads((live.HERE/"rranks.json").read_bytes())["compiler"]
    pinned=json.loads((d.g.HERE/"projection.json").read_bytes())["compiler"]
    check(cc==expected or cc==pinned)
    check(cc["source"]==pinned["source"] and cc["flags"]==pinned["flags"])


def initialize(fn,law,words,case,model):
    mark=t.start()
    data=d.visible(fn,law,words,case,True,0)
    prepare=t.elapsed(mark)
    selected,clock=calibration(model,data.peer,data.own)
    selected.update(path_counts=np.bincount(data.path,minlength=12).tolist(),visible=data.digest)
    return selected,dict(generate=prepare,control=clock)


def host(model,peer,own,tag,batch):
    offset=batch*d.BATCH
    seen=np.zeros(len(peer),dtype=np.uint8)
    def read(ids):
        i=ids-64*offset
        check(i.min()>=0 and i.max()<len(peer) and not seen[i].any())
        seen[i]=1
        return peer[i],own[i]
    mark=t.start()
    sent,arrived,used=live.stream(model,tag,d.BATCH,read,offset=offset,budget=SPEC[1])
    clock=t.elapsed(mark)
    check(np.array_equal(seen,arrived) and np.array_equal(sent>0,seen))
    check(np.array_equal(used,sent==2))
    return sent,clock


def additions(paths):
    baseline=paths[0]
    check(all(x.shape==(d.BATCH*64,) for x in paths.values()))
    result={}
    for tag in TAGS:
        path=paths[tag]
        check(np.array_equal(path[baseline!=0],baseline[baseline!=0]))
        extra=(baseline==0)&(path!=0)
        check(not extra.reshape(-1,64)[:,:32].any())
        paid=extra.reshape(-1,64).sum(axis=1)
        active=extra&(path==2)
        result[tag]=(paid,active)
    return result


@dataclass
class Decision:
    trial:d.Trial
    paths:dict
    indices:np.ndarray
    arms:np.ndarray
    summary:dict
    checksum:str


def decide(fn,law,words,case,model,table,batch):
    mark=t.start()
    trial=d.visible(fn,law,words,case,False,batch)
    clocks=dict(generate=t.elapsed(mark))
    paths={}
    linked=sha256(bytes.fromhex(trial.digest))
    for tag in TAGS if batch%2==0 else TAGS[::-1]:
        paths[tag],clocks[str(tag)]=host(model,trial.peer,trial.own,tag,batch)
    increments=additions(paths)
    union=np.flatnonzero(increments[75][1]|increments[90][1])
    points=(union[:,None]*48+np.arange(48)).reshape(-1)
    mark=t.start()
    if len(points):
        arms=d.d.choose(table,trial.local.reshape(-1)[points],trial.peer.reshape(-1)[points])
    else:
        arms=np.empty((0,2),dtype=np.int8)
    clocks["choose"]=t.elapsed(mark)
    check(arms.shape==(len(points),2))
    change=arms[:,0]!=arms[:,1]
    counts={}
    for tag in TAGS:
        path=paths[tag]
        linked.update(path.tobytes())
        paid,active=increments[tag]
        include=active[points//48]
        check(int(include.sum())==int(active.sum())*48)
        counts[str(tag)]=dict(read=int((path!=0).sum()),used=int((path==2).sum()),extra=int(paid.sum()),
                              added=int(active.sum()),changed=int((change&include).sum()),
                              retry=int((paid>0).sum()),periods=int(active.reshape(-1,64).any(axis=1).sum()))
    counts["union"]=dict(added=len(union),changed=int(change.sum()))
    linked.update(points.astype("<u4").tobytes())
    linked.update(arms.tobytes())
    return Decision(trial,paths,points,arms,counts,linked.hexdigest()),clocks


def panel(fn,law,words,case,model,table):
    mark=t.start()
    selected,past=initialize(fn,law,words,case,model)
    ledger={}
    sums={}
    frequencies=np.zeros(12,dtype=np.int64)
    orders=[]
    for i in range(d.BATCHES):
        batch,clock=decide(fn,law,words,case,model,table,i)
        orders.append(batch.checksum)
        for k,v in batch.summary.items():
            sums.setdefault(k,Counter()).update(v)
        for k,v in clock.items():
            ledger.setdefault(k,Counter()).update(v)
        frequencies+=np.bincount(batch.trial.path,minlength=12)
        if i%16==15:
            print(case,i+1,file=sys.stderr,flush=True)
    check(int(frequencies.sum())==d.FUTURE)
    return dict(admit=selected,path_counts=frequencies.tolist(),totals=sums,batches=orders),dict(
        history=past,future=ledger,total=t.elapsed(mark))


def run(path,packet):
    initial=identity()
    mark=t.start()
    words,digest=d.entropy()
    law=d.law()
    table=d.d.frozen(path)
    result={}
    times={}
    with live.compiled() as (dll,meta),d.g.library() as (fn,cc):
        generator(cc)
        model=live.old.install(dll,packet)
        clocks=dict(setup=t.elapsed(mark))
        for case in d.CASES:
            result[case],times[case]=panel(fn,law,words,case,model,table)
    check(initial==identity() and d.entropy()[1]==digest)
    clocks.update(panel=times,total=t.elapsed(mark))
    return dict(files=initial,entropy=digest,panels=result,numpy=np.__version__,compiler=meta,generator=cc),clocks


if __name__=="__main__":
    record,clock=run(Path(sys.argv[2]),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(clock,indent=2,sort_keys=True),file=file)
    print(json.dumps(record,indent=2,sort_keys=True))
