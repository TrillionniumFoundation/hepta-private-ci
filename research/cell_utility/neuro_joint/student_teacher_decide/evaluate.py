"""Use old simulator traces only. Materialize gate decisions before joining to hidden margins."""
from pathlib import Path
import json
import sys

from . import device as d
from ..student_teacher_alphabet import evaluate as old

t,a,x,p,np,HERE,check=d.t,d.a,d.x,d.p,d.np,d.HERE,d.check
g,m,Q,e,wire=a.g,a.m,a.Q,old.e,old.t
FILES=("selection.json","train.py","power.py","gate.cc","device.py","test_device.py","evaluate.py","test_eval.py",
       "../student_teacher_alphabet/selection.json","../student_teacher_alphabet/train.py",
       "../student_teacher_alphabet/transport.json","../student_teacher_alphabet/transport.py",
       "../student_teacher_alphabet/results.json","../student_teacher_alphabet/evaluate.py",
       "../student_teacher_exchange/evaluate.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def visible(ranks):
    choices,fit,reference,_,seed=wire.sources()
    data,network=old.f.consume(ranks,choices)
    check(choices[-1]==(1,2,6))
    projection,*_=wire.f.r.sources()
    with g.library() as (draw,cc):
        check(cc==projection["compiler"])
        counts=wire.observations(draw,g.tables(projection),seed,reference)
    check(x.digest(counts.tobytes())==network["counts"])
    tags=wire.f.letters(counts,choices[-1])
    check(x.digest(tags.tobytes())==network["measured"]["4"]["tags"])
    peers=np.ascontiguousarray(data[:,:,2])
    check(np.array_equal(peers,old.l.indices(tags,4)))
    return peers,tags,seed,network["measured"]["4"]["batches"]["16"]


def route(kernel,peers,tags,selection):
    groups=np.stack([(tags==j).sum(axis=1) for j in range(4)],axis=1)
    expected=np.asarray([old.l.rank(v.tolist()) for v in groups],dtype=np.uint16)
    masks,clocks={},{}
    for level in t.LEVELS:
        trials=selection["levels"][str(level)]["tables"]
        for name,record in sorted(trials.items()):
            label=f"{level}_{name}"
            body=bytes.fromhex(record["bits"])
            check(x.digest(body)==record["digest"] and len(body)==t.SIZE)
            mark=x.source.timestamp()
            ids,enabled=d.apply(kernel,peers,tags,body)
            clocks[label]=p.interval(mark)
            check((ids==expected[:,None]).all() and (enabled==enabled[:,:1]).all())
            check(np.array_equal(enabled[:,0],np.asarray(t.read(body))[expected]))
            masks[label]=enabled[:,0].astype(bool)
    return expected,masks,clocks


def contrast(selected,baseline,limit):
    (now,trigger,arm),(prior,oldtime,oldarm)=selected,baseline
    stats=e.difference(now,prior,limit,(arm,oldarm),(trigger,oldtime))
    return {key:stats[key] for key in ("delta","up","down","same","panels_up","panels_down","panels_same",
                                      "worst","best","different_arms","different_first")}


def group(gains,records,mask,baseline,limit):
    first=records[:,:,:,0]
    local,both=first[:,:,3],first[:,:,2]
    check(mask.shape==(len(first),) and mask.dtype==np.bool_)
    selected=np.where(mask[:,None],both,local)
    arm=np.where(mask[:,None],records[:,:,2,1],records[:,:,3,1])
    score,summary=e.evaluate(gains,selected)
    policy=score,selected,arm
    always=contrast(policy,baseline[0],limit)
    normal=contrast(policy,baseline[1],limit)
    difference=baseline[0][0]-baseline[1][0]
    rate=Q(int(mask.sum()),len(first))
    random=rate*Q(e.average(difference))
    check(np.array_equal(score-baseline[1][0],mask[:,None]*difference))
    check(Q(normal["delta"])-Q(always["delta"])==Q(e.average(difference)))
    return dict(active=int(mask.sum()),active_rate=str(rate),descriptive=summary,versus_local=normal,
                versus_all=always,random=str(random),over_random=str(Q(normal["delta"])-random))


def join(data,masks,seed):
    frozen=json.loads((wire.HERE/"selection.json").read_bytes())
    earlier=json.loads((wire.HERE/"results.json").read_bytes())
    check(frozen["files"]==old.f.identity() and frozen["choices"]==x.digest(data))
    check(earlier["selection"]==x.digest((wire.HERE/"selection.json").read_bytes()))
    records=np.frombuffer(data,dtype="<u2").reshape(-1,m.P,4,2).astype(np.int64)
    check(len(records)==sum(g.PANEL.values()))
    values=e.gain_table()
    limit=e.REMAINING*int(np.abs(values).max())
    classes={}
    for name,category,left,right,offset in wire.slices():
        if name=="train":
            continue
        check(name==category and not earlier["classes"][name]["used_to_fit"])
        rows=records[offset:offset+right-left]
        people=np.stack([g.profiles(seed,category,j) for j in range(left,right)])
        gains=values[people]
        baseline=[]
        fixed=earlier["classes"][name]
        costs=fixed["alphabets"]["4"]["methods"]["16"]
        for column,stats in ((2,costs["stats"]),(3,fixed["local"])):
            starts=rows[:,:,column,0]
            check(((starts==0)|(starts>=54)).all())
            score,info=e.evaluate(gains,starts)
            check(info==stats)
            baseline.append((score,starts,rows[:,:,column,1]))
        portion=lambda vector:vector[offset:offset+right-left]
        trials={label:group(gains,rows,portion(mask),baseline,limit) for label,mask in masks.items()}
        classes[name]=dict(panels=len(rows),devices=gains.size,wire=costs["price"]["wire"],
                           always=costs["stats"],local=fixed["local"],
                           delta=costs["pairs"]["local"]["delta"],trials=trials)
    return classes


def run(ranks,records):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==t.identity() and selection["main"]==5)
    mark=x.source.timestamp()
    peers,tags,seed,ledger=visible(ranks)
    clocks=dict(prepare=p.interval(mark))
    mark=x.source.timestamp()
    with d.compiled() as (kernel,version):
        clocks["compile"]=p.interval(mark)
        ids,masks,clocks["lookup"]=route(kernel,peers,tags,selection)
    mark=x.source.timestamp()
    classes=join(records,masks,seed)
    clocks["score"]=p.interval(mark)
    check(files==identity())
    return dict(files=files,ledger=ledger,compiler=version,keys=x.digest(ids.astype("<u2").tobytes()),
                devices=peers.size,categories=classes,
                decisions={k:x.digest(v.astype(np.uint8).tobytes()) for k,v in masks.items()}),clocks


if __name__=="__main__":
    result,timing=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(timing,sort_keys=True,indent=2),file=clock)
    print(json.dumps(result,sort_keys=True,indent=2))
