"""Two new simulated sequences, with all decisions committed before any utility evaluation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import receiver as r
from ..student_teacher_confirm import train as sim

t,HERE,g,np,check=r.t,r.HERE,r.g,r.np,r.check
f,b,tree=sim.f,sim.b,sim.t.tree
COUNT=6144
BLOCK=1024
KINDS=(g.t.HIDDEN,g.t.ONE)
FILES=("PLAN.md","selection.json","fit.py","receiver.py","confirm.py","test_confirm.py",
       "score.py","audit.py","test_score.py","../student_teacher_admit/selection.json",
       "../student_teacher_watch/monitor.py","../student_teacher_watch/monitor.cc",
       "../student_teacher_likelihood/device.cc","../student_teacher_confirm/train.py",
       "../student_teacher_tilt/PROOF.md","../student_teacher_tilt/ERRATUM.md",
       "../student_teacher_tilt/constants.json","../student_teacher_alphabet/tree.cc",
       "../student_teacher_alphabet/tree.py","../student_teacher_alphabet/fit.py",
       "../student_teacher_exchange/generator.py","../student_teacher_exchange/projection.json",
       "../student_teacher_exchange/evaluate.py","../student_teacher_packet/shipping.json",
       "../student_teacher_packet/packet.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def entropy():
    raw=(HERE/"seed.txt").read_bytes()
    sim.x.source.b.d.t.parse(raw)
    data=bytes.fromhex(raw.decode().strip())
    check(len(data)==32)
    for name in ("confirm","tilt","exchange"):
        check(data!=bytes.fromhex((HERE/f"../student_teacher_{name}/seed.txt").read_text().strip()))
    return int.from_bytes(data,"little"),sha256(raw).hexdigest()


def point(number,j):
    check(type(number) is int and 0<=number<1<<256 and 0<=j<COUNT)
    return number+((32+j//BLOCK)<<256),j%BLOCK


def population(number,kind):
    check(kind in KINDS)
    return np.stack([g.profiles(value,kind,index) for value,index in (point(number,j) for j in range(COUNT))])


def prefix(draw,law,number,j,kind):
    value,index=point(number,j)
    people=g.profiles(value,kind,index)
    initial=g.initial(value,kind,index)
    data,current=g.draw(draw,law,value,kind,index,people,initial,g.PREFIX)
    return value,index,people,current,data


def communicate(draw,law,number,exe,kind):
    mark=t.start()
    counts=np.stack([(prefix(draw,law,number,j,kind)[4]==4).sum(axis=1) for j in range(COUNT)]).astype(np.uint8)
    clock=dict(draw=t.elapsed(mark))
    mark=t.start()
    tags=f.letters(counts,sim.packet.wire.CUTS)
    clock["encode"]=t.elapsed(mark)
    ranks,ledger,clock["tree"]=tree.exchange(exe,tags,4,1)
    check(ledger==tree.ledger(COUNT,4,1) and ledger["sends"]==145)
    report=dict(ledger=ledger,counts=sha256(counts.tobytes()).hexdigest(),
                tags=sha256(tags.tobytes()).hexdigest(),ranks=sha256(ranks.astype("<u2").tobytes()).hexdigest())
    return ranks,tags,report,clock


def panel(draw,law,number,j,kind,table,matrix,ranks):
    mark=t.start()
    value,index,people,current,first=prefix(draw,law,number,j,kind)
    costs=dict(prefix=t.elapsed(mark))
    mark=t.start()
    counts,plan,prices=f.features(first,table)
    costs["common"]=t.elapsed(mark)
    predicted={}
    for tag in (("local","four") if j%2 else ("four","local")):
        mark=t.start()
        predicted[tag]=f.select(plan,matrix[ranks] if tag=="four" else None)
        costs[tag]=t.elapsed(mark)
    mark=t.start()
    suffix,_=g.draw(draw,law,value,kind,index,people,current,g.CONTINUE)
    opening,_=b.decide(table.policy,prices,suffix[:,:-1])
    out=np.stack([f.records(opening,predicted[key]) for key in ("four","local")],axis=1)
    check(out.shape==(48,2,2) and out.dtype==np.dtype("<u2"))
    costs["suffix"]=t.elapsed(mark)
    return counts,out,np.hstack((first,suffix)),costs


def replay(number,kind,draw,law,exe,adapters,cfg,table,matrix):
    ranks,tags,network,clock=communicate(draw,law,number,exe,kind)
    commands,clock["control"]=r.receive(adapters,cfg,ranks,tags)
    actions,checks=r.dump(commands)
    count_hash=sha256()
    codes=sha256()
    outputs=[]
    phases={}
    sim.u.relative.cache_clear()
    noted=t.start()
    for j in range(COUNT):
        counts,record,observed,measures=panel(draw,law,number,j,kind,table,matrix,ranks[j])
        outputs.append(record.tobytes())
        count_hash.update(counts.tobytes())
        codes.update(observed.tobytes())
        for key,v in measures.items():
            phases.setdefault(key,Counter()).update(v)
        if (j+1)%512==0:
            print(kind,j+1,round(t.elapsed(noted)["wall"]/1e9,2),file=sys.stderr,flush=True)
    clock["students"]=t.elapsed(noted)
    clock["phases"]=phases
    check(count_hash.hexdigest()==network["counts"] and len(actions)==COUNT*2)
    binary=actions+b"".join(outputs)
    item=dict(network=network,commands=checks,observations=codes.hexdigest(),
              decisions=sha256(binary).hexdigest(),panels=COUNT,windows=COUNT*48,
              epochs=COUNT//r.N,events=COUNT*48*512,bytes=len(binary))
    return item,binary,clock


def run(base,body,stream):
    files=identity()
    record=json.loads((HERE/"selection.json").read_bytes())
    check(record["files"]==r.f.identity() and record["start_fresh"] and record["selected"] is not None)
    number,seed=entropy()
    full=t.start()
    payload,best,compiler,shipping=sim.sources()
    projection,response,(earlier,_,_)=sim.r.sources()
    law=g.tables(projection)
    times={}
    reports={}
    combined=sha256()
    mark=t.start()
    with g.library() as (draw,gen),sim.u.a.library() as (fn,resp),b.c.library() as (risk,risk_cc),\
            sim.l.compiled() as (rebuild,link),tree.compiled() as (exe,tree_cc),r.m.compiled() as (kernel,monitor):
        check(gen==projection["compiler"] and resp==response["compiler"])
        check(risk_cc==earlier["compiler"] and link==compiler)
        check(g.endpoints(draw,law)==projection["endpoints"])
        times["build"]=t.elapsed(mark)
        mark=t.start()
        models,cfg,release=r.bind(kernel,base,body,record)
        times["open"]=t.elapsed(mark)
        direct,matrix,times["rebuild"]=sim.packet.rebuild(rebuild,payload,best)
        check(sim.x.digest(direct)==shipping["transfers"]["PKM1"]["wire"])
        del direct
        table,profile,times["student"]=b.prepare(risk,fn,earlier)
        check(profile==response["profiles"])
        for kind in KINDS:
            receipt,data,clock=replay(number,kind,draw,law,exe,models,cfg,table,matrix)
            reports[kind]=receipt
            times[kind]=clock
            stream.write(data)
            combined.update(data)
    times["all"]=t.elapsed(full)
    check(files==identity() and seed==entropy()[1])
    return dict(files=files,seed=seed,compiler=monitor,exchange=tree_cc,packet=release,lookup=best["lookup"],
                student_bytes=shipping["transfers"]["PKS1_zlib"]["bytes"],groups=reports,
                digest=combined.hexdigest()),times


if __name__=="__main__":
    with Path(sys.argv[4]).open("xb") as stream:
        posted,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),stream)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(posted,indent=2,sort_keys=True))
