"""Feed three constructed history decisions into the same exposed 104 future periods."""

from hashlib import sha256
from itertools import combinations_with_replacement
from math import comb
import json
from pathlib import Path
import sys

from . import device as d
from ..student_teacher_round import replay as old
from ..student_teacher_slope import replay as reference
from ..student_teacher_recovery import replay as bill

check,t,np,HERE=d.check,d.t,d.np,d.HERE
CHOICES="2e913f4b5ec35a6b6054b0e437e8079c0c117c267bfdc7a68656f9c66fec81ff"
FILES=("PLAN.md","__init__.py","device.py","test_device.py","receiver.cc","replay.py","test_replay.py",
       "../student_teacher_suffixbound/price.json","../student_teacher_round/replay.py",
       "../student_teacher_round/receiver.cc","../student_teacher_ratio/replay.py",
       "../student_teacher_slope/device.cc","../student_teacher_slope/replay.py",
       "../student_teacher_slope/results.json","../student_teacher_recovery/replay.py",
       "../student_teacher_recovery/device.py","../student_teacher_duo/selection.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def rank(x,y,z):
    return x+comb(y+1,2)+comb(z+2,3)


def examples(model,states):
    terms=np.frombuffer(model.packet,dtype="<i2",count=20825)
    found={}
    for x,y,z in combinations_with_replacement(range(49),3):
        j=rank(x,y,z)
        value=states[1070+int(terms[j])]
        if value in found:
            continue
        own=[0]*x+[1]*(y-x)+[2]*(z-y)+[3]*(48-z)
        peer=[rank(x-int(i==0),y-int(i<2),z-int(i<3)) for i in own]
        check(all(model.dll.key_for(key,i)==j for key,i in zip(peer,own,strict=True)))
        found[value]=(peer,own)
    check(len(found)==8)
    return found


def construct(values,n,target):
    for i,x in enumerate(values):
        for j,y in enumerate(values):
            if x>=y:
                continue
            for k,z in enumerate(values):
                m,r=divmod(target-z-(n-1)*x,y-x)
                if r==0 and 0<=m<n:
                    indices=[i]*(n-1-m)+[j]*m+[k]
                    check(sum(values[p] for p in indices)==target)
                    return indices
    raise ArithmeticError("No integer boundary history")


def history(model,symbols,target,n):
    indices=construct(model.score,n,target)
    records=[symbols[j] for idx in indices for j in divmod(idx,8)]
    peers,own=zip(*records,strict=True)
    return [d.prior.observation(ranks,labels) for ranks,labels in zip(
        np.asarray(peers).T,np.asarray(own).T,strict=True)]


def cases(model,symbols):
    spec=(1625,4096,0)
    wire=model.tables["166"][spec]
    cuts=d.g.HEADER.unpack(wire[:24])[-2:]
    check(cuts==(2061,16705))
    trials=[]
    enabled=d.Grant(True,True,True,True,0)
    for target in (cuts[0]-1,cuts[0],cuts[1]-1,cuts[1]):
        fields=history(model,symbols,target,spec[0])
        evidence=d.admit(model,spec,wire,fields,enabled)
        check(evidence==(old.prior.lookup(target,cuts),target))
        trials.append([target,d.route(evidence[0],enabled,spec[1])])
    disabled=d.Grant(False,True,True,True,0)
    check(d.admit(model,spec,wire,fields,disabled)==(0,0))
    check(d.admit(model,spec,wire,fields,d.Grant(True,True,True,True,1))==(0,0))
    check(d.admit(model,spec,wire[:-1],fields,enabled)==(0,0))
    fields[-1][5][-1]=0
    check(d.admit(model,spec,wire,fields,enabled)==(0,0))
    return trials


def project(model,own):
    keys=np.asarray([rank(int((row==0).sum()),int((row<=1).sum()),int((row<=2).sum())) for row in own])
    anchor=d.prior.d.mass.h.prior.picks()["exact"]
    full=d.prior.d.baseline.config(anchor["first"],471,"retired",anchor["second"])
    first=d.prior.d.baseline.reference(model,model.controls[0],keys)
    always=d.prior.d.baseline.reference(model,full,keys)
    labels=d.prior.d.admission(model,first,keys)
    return {0:first,75:d.prior.d.combine(first,always,labels,-454,6),
            90:d.prior.d.combine(first,always,labels,-286,0)}


def scheduled(model,tag,ranks,own,expected,withdraw=None,drop=None):
    hits=np.zeros(len(own),dtype=np.uint8)
    def observer(ids):
        check(not hits[ids].any() and (expected[ids]>0).all())
        hits[ids]+=1
        x,y=ranks[ids].copy(),own[ids].copy()
        if drop is not None:
            x[ids==drop,47]=65535
        return x,y
    sent,arrived,active=d.stream(model,tag,len(own)//64,observer,withdraw=withdraw)
    check(np.array_equal(hits,sent>0))
    if withdraw is not None:
        check(not hits[withdraw:].any() and not active[withdraw:].any())
        check(np.array_equal(sent[:withdraw],expected[:withdraw]))
    if drop is not None:
        block=(drop//64+1)*64
        check(hits[drop]==1 and arrived[drop]==0 and not hits[drop+1:block].any())
        check(not active[drop:block].any() and np.array_equal(expected[block:],sent[block:]))
    if withdraw is None and drop is None:
        check(np.array_equal(expected,sent) and np.array_equal(arrived,sent>0))
        check(np.array_equal(active,expected==2))
    return sent,dict(sent=int(hits.sum()),received=int(arrived.sum()),active=int(active.sum()),
                     wire=145*int(hits.sum()),digest=sha256(sent.tobytes()).hexdigest())


def run(packet,raw,choices):
    start=t.start()
    files=identity()
    check(sha256(raw).hexdigest()==old.ARCHIVE and sha256(choices).hexdigest()==CHOICES)
    first=reference.r.prior.archive.t.a.TRAIN
    ranks,own,seed,_=reference.r.group.visible(raw)
    ranks,own=ranks[first:].astype(np.uint16),own[first:].astype(np.uint8)
    check(ranks.shape==own.shape==(6656,48))
    timings={}
    with d.compiled() as (dll,compiler):
        model=d.install(dll,packet)
        seen,keys=old.prior.reverse(dll,packet)
        states=old.first.classify(keys,old.first.edges(model.body,model.score))
        begin=t.start()
        pairs=old.first.scan(dll,packet,model.tables["166"],keys,states,model.score,model.book["166"])
        corners,clock=old.first.corners(dll,packet,model.tables,keys,states,model.score,model.book)
        old_episodes=old.first.archive(dll,packet,model.tables["166"],ranks,own,seen,states,model.score,model.book["166"])
        tests=cases(model,examples(model,states))
        check({z[1] for z in tests}=={0,75,90})
        calibration=t.elapsed(begin)
        ref=project(model,own)
        actions={}
        summary={}
        for tag in (0,75,90):
            now=t.start()
            actions[tag],record=scheduled(model,tag,ranks,own,ref[tag])
            timings[tag]=t.elapsed(now)
            stats=bill.accounting(actions[tag])
            check(record["wire"]==stats["wire"] and record["active"]==stats["active"])
            summary[tag]=dict(future=record,counts=stats,control_bytes=len(model.controls[tag]))
        disabled=d.route(90,d.Grant(True,False,True,True,0),4096)
        _,silence=scheduled(model,disabled,ranks,own,np.zeros_like(ref[0]))
        check(not silence["sent"])
        local=d.route(90,d.Grant(True,True,False,True,0),4096)
        check(local==0 and scheduled(model,local,ranks,own,ref[0])[1]==summary[0]["future"])
        chosen=np.flatnonzero(ref[90]==2)
        stop=int(chosen[len(chosen)//2]) if len(chosen) else 64
        _,revoked=scheduled(model,90,ranks,own,ref[90],withdraw=stop)
        _,interrupted=scheduled(model,90,ranks,own,ref[90],drop=stop)
    scores,index=reference.archive.read_scores(choices,seed,first)
    response=reference.old.response(scores,actions)
    historical=d.read("../student_teacher_slope/results")
    for name,ids in index.items():
        partial=reference.old.response(scores[ids],{tag:path[ids] for tag,path in actions.items()})
        for tag in (75,90):
            check(partial[tag]==historical["stable"][name][d.g.FROZEN[tag]])
    check(files==identity())
    return dict(files=files,compiler=compiler,archive=old.ARCHIVE,choices=CHOICES,pairs=pairs,corners=corners,
                old=old_episodes,boundaries=tests,policies=summary,marginal=response,denied=silence,
                withdrawn_at=stop,revoked=revoked,interrupted=interrupted),dict(
        total=t.elapsed(start),history=calibration,repeats=clock,stream=timings)


if __name__=="__main__":
    report,clock=run(*(Path(z).read_bytes() for z in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
