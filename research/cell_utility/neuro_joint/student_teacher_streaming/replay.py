"""Verify live calls against the archived batch, prior causal host and analytic policy."""
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import sys

from . import bridge as live
from ..student_teacher_rollin import replay as prev

np,t,check,HERE=live.np,live.t,live.check,live.HERE
TAGS=(0,75,90)
FILES=("PLAN.md","__init__.py","stream.cc","bridge.py","test_bridge.py","replay.py","test_replay.py","rranks.json",
       "../student_teacher_decide/evaluate.py","../student_teacher_alphabet/transport.py",
       "../student_teacher_rollin/results.json","../student_teacher_rollin/runtime.json",
       "../student_teacher_rollin/receiver.cc","../student_teacher_rollin/device.py",
       "../student_teacher_rollin/replay.py","../student_teacher_recovery/device.py")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def reader(ranks,own,expected,drop=None,collision=False):
    hits=np.zeros(len(expected),dtype=np.uint8)
    def read(ids):
        check(not hits[ids].any() and (expected[ids]>0).all())
        hits[ids]+=1
        p=ranks[ids]
        if drop is not None:
            mask=ids==drop
            if collision:
                p[mask,47]=(p[mask,47]+1)%19600
            else:
                p[mask,47]=65535
        return p,own[ids]
    return hits,read


def checked(model,tag,ranks,own,expected,withdraw=None,drop=None,collision=False):
    hits,read=reader(ranks,own,expected,drop,collision)
    sent,arrived,active=live.stream(model,tag,len(ranks)//64,read,withdraw=withdraw)
    check(np.array_equal(hits,sent>0))
    target=expected.copy()
    if withdraw is not None:
        target[withdraw:]=0
    if drop is not None:
        target[drop+1:64*(1+drop//64)]=0
    check(np.array_equal(target,sent))
    complete=target>0
    if drop is not None:
        check(complete[drop])
        complete[drop]=False
    check(np.array_equal(complete,arrived) and np.array_equal((target==2)&complete,active))
    return sent,dict(sent=int(hits.sum()),received=int(arrived.sum()),active=int(active.sum()),
                     wire=145*int(hits.sum()),digest=sha256(sent.tobytes()).hexdigest())


def recorded(model,tag,ranks,own,expected,prior):
    # The separate old host and static reference are used only for audit.
    calls,summary=checked(model,tag,ranks,own,expected)
    previous,record=prev.scheduled(model,tag,ranks,own,expected)
    check(np.array_equal(previous,calls) and summary==record==prior["policies"][str(tag)]["future"])
    requests,actions=live.old.prior.d.baseline.apply(model,model.controls[tag],ranks,own,np.ones_like(own))
    check((requests==calls[:,None]).all() and ((actions==2)==(calls[:,None]==2)).all())
    return summary


def space(model,tag,count,meta):
    # Payload size at the object/vector level. No allocator overhead or foreign buffers.
    return dict(packet=len(model.packet),control=len(model.controls[tag]),object=meta["session"],
                endpoints=count*48*meta["node"],request_code=count)


def timed(model,period,count,ranks,own,paths):
    elapsed={tag:[] for tag in TAGS}
    def read(ids):
        return ranks[ids],own[ids]
    spans=slice(64*period,64*(period+count))
    for i in range(9):
        for tag in TAGS[::-1] if i%2 else TAGS:
            mark=t.start()
            sent,arrived,used=live.stream(model,tag,count,read,offset=period)
            elapsed[tag].append(t.elapsed(mark))
            target=paths[tag][spans]
            check(np.array_equal(sent,target) and np.array_equal(arrived,target>0) and np.array_equal(used,target==2))
    metrics={}
    for tag,rows in elapsed.items():
        times={name:median([r[name] for r in rows]) for name in ("cpu","wall")}
        metrics[tag]=dict(raw=rows,median=times,ns_per_node_period={name:v/(count*48) for name,v in times.items()})
    return metrics


def visible(raw):
    # The original role generator also pinned g++ 14. Verify the exact source,
    # flags, simulator counts, all tags and ranks when switching compilers.
    group=prev.reference.r.group
    wire=group.wire
    choices,_,reference,_,seed=wire.sources()
    data,network=group.old.f.consume(raw,choices)
    check(choices[-1]==(1,2,6))
    projection,*_=wire.f.r.sources()
    with group.g.library() as (draw,cc):
        check(all(cc[k]==projection["compiler"][k] for k in ("source","flags")))
        counts=wire.observations(draw,group.g.tables(projection),seed,reference)
    check(sha256(counts.tobytes()).hexdigest()==network["counts"])
    tags=wire.f.letters(counts,choices[-1])
    check(sha256(tags.tobytes()).hexdigest()==network["measured"]["4"]["tags"])
    peers=np.ascontiguousarray(data[:,:,2])
    check(np.array_equal(peers,group.old.l.indices(tags,4)))
    check(cc==json.loads((HERE/"rranks.json").read_bytes())["compiler"] or cc==projection["compiler"])
    return peers,tags,cc


def run(packet,raw):
    mark=t.start()
    files=identity()
    prior=live.old.read("../student_teacher_rollin/results")
    check(prior["files"]==prev.identity() and sha256(raw).hexdigest()==prev.old.ARCHIVE)
    first=prev.reference.r.prior.archive.t.a.TRAIN
    ranks,own,generator=visible(raw)
    ranks,own=ranks[first:].astype(np.uint16),own[first:].astype(np.uint8)
    check(ranks.shape==own.shape==(6656,48))
    n=len(ranks)//64
    with live.compiled() as (dll,meta):
        model=live.old.install(dll,packet)
        paths=prev.project(model,own)
        policies={tag:recorded(model,tag,ranks,own,paths[tag],prior) for tag in TAGS}
        fail=prior["withdrawn_at"]
        tests=dict(denied=checked(model,None,ranks,own,np.zeros(len(ranks),dtype=np.uint8))[1],
                   revoked=checked(model,90,ranks,own,paths[90],withdraw=fail)[1],
                   interrupted=checked(model,90,ranks,own,paths[90],drop=fail)[1],
                   collision=checked(model,90,ranks,own,paths[90],drop=fail,collision=True)[1])
        check(tests["collision"]==tests["interrupted"])
        check(all(tests[k]==prior[k] for k in ("denied","revoked","interrupted")))
        single=fail//64
        clock=dict(single=timed(model,single,1,ranks,own,paths),batch=timed(model,0,n,ranks,own,paths))
        usage={count:{tag:space(model,tag,count,meta) for tag in TAGS} for count in (1,n)}
    check(files==identity())
    clock["total"]=t.elapsed(mark)
    return dict(files=files,archive=prev.old.ARCHIVE,generator=generator,periods=n,endpoint_slots=48*len(own),
                single=single,interrupt=fail,compiler=meta,policies=policies,tests=tests,native_bytes=usage),clock


if __name__=="__main__":
    record,clock=run(*(Path(q).read_bytes() for q in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(clock,sort_keys=True,indent=2),file=file)
    print(json.dumps(record,sort_keys=True,indent=2))
