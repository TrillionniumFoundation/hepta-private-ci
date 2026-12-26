"""Simulation diagnostics after policy lock. Only the historic exposed sequence is inspected."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import train as t
from ..student_teacher_pilot import replay as prev,drift

x,check,e,b,np,HERE,a=t.a.x,t.check,prev.e,t.b,t.a.np,t.HERE,t.a
FILES=("selection.json","coupling.json","replay.py","test_replay.py","train.py","curve.py",
       "../student_teacher_pilot/selection.json","../student_teacher_pilot/results.json",
       "../student_teacher_pilot/price.json","../student_teacher_pilot/replay.py",
       "../student_teacher_pilot/drift.py","../student_teacher_confirm/results.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def signal(raw,selected):
    start=t.at()
    peers,tags,seed,_=prev.prev.visible(raw)
    costs=dict(visible=t.elapsed(start))
    table=bytes.fromhex(selected["signal"])
    check(x.digest(table)==selected["digest"])
    prior=json.loads((prev.prev.HERE/"results.json").read_bytes())
    with prev.prev.d.compiled() as (kernel,info):
        check(info==prior["compiler"])
        marked=t.at()
        ids,use=prev.prev.d.apply(kernel,peers,tags,table)
        costs["read"]=t.elapsed(marked)
    check((ids==ids[:,0:1]).all() and (use==use[:,0:1]).all())
    check(x.digest(ids[:,0].astype("<u2").tobytes())==prior["keys"])
    check(np.array_equal(np.asarray(t.d.read(table))[ids[:,0]],use[:,0]))
    return seed,use[:,0].astype(bool),costs,prior


def accounting(entry,fees,read,gains):
    bounds={}
    for group,state in entry["states"].items():
        factor=lambda k:Q(state[k][1],t.s.GRID*b.EPOCH)
        wire=factor("sent")*Q(145,48)
        cpu=factor("sent")*Q(fees["tree"])+factor("pilot")*read+factor("active")*Q(fees["extra_choice"])
        record=dict(cpu=str(cpu),wire=str(wire))
        if group=="hidden":
            value=Q(state["active"][0],t.s.GRID*b.EPOCH)*gains
            record.update(lower=str(value),cpu_crossing=str(value/cpu),wire_crossing=str(value/wire))
        bounds[group]=record
    return bounds


def cases(record,history,earlier,flags,seed,body):
    old=json.loads((prev.prev.wire.HERE/"selection.json").read_bytes())
    check(old["files"]==prev.prev.old.f.identity() and x.digest(body)==old["choices"])
    decoded=np.frombuffer(body,dtype="<u2").reshape(-1,48,4,2).astype(np.int64)
    check(len(flags)==len(decoded)==sum(a.g.PANEL.values()))
    scores=e.gain_table()
    limit=e.REMAINING*int(np.abs(scores).max())
    output={}
    for name,category,left,right,offset in prev.prev.wire.slices():
        if name=="train":
            continue
        size=right-left
        check(size%b.EPOCH==0)
        rows=decoded[offset:offset+size]
        bits=flags[offset:offset+size]
        populations=np.stack([a.g.profiles(seed,category,j) for j in range(left,right)])
        gains=scores[populations]
        base=[]
        for j,reference in ((2,"always"),(3,"local")):
            when=rows[:,:,j,0]
            reward,stats=e.evaluate(gains,when)
            check(earlier["categories"][name][reference]==stats)
            base.append((reward,when,rows[:,:,j,1]))
        prior=history["classes"][name]["methods"]
        trials={}
        for tag,config in (("adaptive",record["adaptive"]),("fixed",record["fixed"]["solution"])):
            trial=prev.analyze(rows,gains,bits,config["policy"],base,limit,145)
            previous=Q(prior[tag]["versus_local"]["delta"])
            current=Q(trial["versus_local"]["delta"])
            trial["paired_with_previous_signal"]=str(current-previous)
            trial["wire_change"]=trial["wire"]-prior[tag]["wire"]
            trials[tag]=trial
        output[name]=dict(panels=size,periods=size//b.EPOCH,positives=int(bits.sum()),
                          local=earlier["categories"][name]["local"]["within"],trials=trials)
    return output


def run(ranks,body):
    files=identity()
    record=json.loads((HERE/"selection.json").read_bytes())
    check(record["files"]==t.identity())
    old=json.loads((prev.HERE/"results.json").read_bytes())
    check(old["files"]==prev.identity() and old["unit"]==145 and old["batch"]==1)
    fee=json.loads((prev.HERE/"price.json").read_bytes())
    proof=json.loads((HERE/"../student_teacher_confirm/results.json").read_bytes())
    check(Q(proof["primary"]["lower"])==Q(423817,10**9))
    seed,bits,clock,earlier=signal(ranks,record)
    count=earlier["devices"]
    read=Q(clock["read"]["cpu"],10**9*count)
    check(count==len(bits)*48 and read>0)
    marked=t.at()
    results=cases(record,old,earlier,bits,seed,body)
    clock["exposed"]=t.elapsed(marked)
    stress={}
    for tag,rule in (("adaptive",record["adaptive"]),("fixed",record["fixed"]["solution"])):
        stress[tag]=drift.changes(rule["policy"],record["rates"])
        clock[tag]=accounting(rule,fee,read,Q(proof["primary"]["lower"]))
    check(files==identity())
    return dict(files=files,cases=results,stress=stress,grid=t.s.GRID,
                observed_signal=x.digest(bits.astype(np.uint8).tobytes()),devices=count),clock


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
