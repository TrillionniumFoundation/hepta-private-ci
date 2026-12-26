"""Fit nothing. Verify the old gate, send real four-category messages and lock decisions."""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from ..student_teacher_alphabet import transport as t
from ..student_teacher_packet import packet as packet
from ..student_teacher_tilt import mean

f,x,m,np,g,p,check=t.f,t.x,t.m,t.np,t.g,t.p,t.check
r,u,b,l=f.r,f.u,f.b,f.l
HERE=Path(__file__).parent
BLOCK=3072
N=2*BLOCK
WIDTH=16
CATEGORY=g.t.HIDDEN
FILES=("__init__.py","PLAN.md","train.py","evaluate.py","test_confirm.py","audit.py",
       "../student_teacher_alphabet/fit.json","../student_teacher_alphabet/results.json",
       "../student_teacher_alphabet/selection.json","../student_teacher_alphabet/fit.py",
       "../student_teacher_alphabet/train.py","../student_teacher_alphabet/evaluate.py",
       "../student_teacher_alphabet/tree.py","../student_teacher_alphabet/tree.cc",
       "../student_teacher_packet/packet.py","../student_teacher_packet/shipping.json",
       "../student_teacher_deadline/limits.json","../student_teacher_tilt/constants.json",
       "../student_teacher_tilt/mean.py","../student_teacher_tilt/seed.txt",
       "../student_teacher_exchange/seed.txt","../student_teacher_exchange/policies.py",
       "../student_teacher_exchange/evaluate.py","../student_teacher_exchange/generator.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def gate():
    result=json.loads((t.HERE/"results.json").read_bytes())
    check(result["selection"]==x.digest((t.HERE/"selection.json").read_bytes()))
    old=result["classes"][CATEGORY]
    check(old["panels"]==3584 and old["offset"]==512 and not old["used_to_fit"])
    comparison=old["alphabets"]["4"]["methods"][str(WIDTH)]["pairs"]["local"]
    check(Q(comparison["delta"])>0)
    deadline=json.loads((HERE/"../student_teacher_deadline/limits.json").read_bytes())
    check(deadline["family"]["earliest"]>=WIDTH-1+7)
    mean.load()
    return comparison["delta"]


def sources():
    gate()
    weights,corr,best,compiler=packet.source()
    record=json.loads((packet.HERE/"shipping.json").read_bytes())
    check(record["files"]==packet.identity() and best["lookup"]==record["lookup"])
    payload=packet.compact(weights,corr)
    delivered=zlib.compress(payload,9)
    digest=record["transfers"]["PKS1_zlib"]["wire"]
    verified=packet.wire.read(delivered,packet.wire.PARAM,True,bytes.fromhex(digest))
    check(x.digest(verified)==record["transfers"]["PKS1"]["wire"])
    return verified,best,compiler,record


def seed():
    raw=(HERE/"seed.txt").read_bytes()
    x.source.b.d.t.parse(raw)
    data=bytes.fromhex(raw.decode().strip())
    prior=bytes.fromhex((mean.HERE/"seed.txt").read_text().strip())
    number=int.from_bytes(data,"little")
    check(len(data)==32 and number!=g.seed()[0] and data!=prior)
    return number,x.digest(raw)


def point(number,j):
    check(0<=number<1<<256 and 0<=j<N)
    return number+((3+j//BLOCK)<<256),j%BLOCK


def prefix(draw,law,number,j):
    value,index=point(number,j)
    people=g.profiles(value,CATEGORY,index)
    actor=g.initial(value,CATEGORY,index)
    data,current=g.draw(draw,law,value,CATEGORY,index,people,actor,g.PREFIX)
    return value,index,people,current,data


def traffic(draw,law,number,exe):
    start=x.source.timestamp()
    counts=np.stack([(prefix(draw,law,number,j)[4]==4).sum(axis=1) for j in range(N)]).astype(np.uint8)
    clock=dict(draw=p.interval(start))
    noted=x.source.timestamp()
    tags=f.letters(counts,packet.wire.CUTS)
    clock["encode"]=p.interval(noted)
    ranks,ledger,clock["transport"]=t.tree.exchange(exe,tags,4,WIDTH)
    check(ledger==t.tree.ledger(N,4,WIDTH))
    report=dict(ledger=ledger,counts=x.digest(counts.tobytes()),tags=x.digest(tags.tobytes()),
                ranks=x.digest(ranks.astype("<u2").tobytes()))
    return ranks,report,clock


def panel(draw,law,number,j,table,fn,weights,rank):
    noted=x.source.timestamp()
    value,index,people,current,known=prefix(draw,law,number,j)
    costs=dict(generate=p.interval(noted))
    noted=x.source.timestamp()
    counts,plan,prices=f.features(known,table)
    costs["common"]=p.interval(noted)
    choices={}
    for method in (("local","four") if j%2 else ("four","local")):
        noted=x.source.timestamp()
        choices[method]=f.select(plan,weights[rank] if method=="four" else None)
        costs[method]=p.interval(noted)
    (original,_,reference),phases=u.select(table,fn,known)
    check(np.array_equal(prices,reference))
    check(np.array_equal(choices["local"],original[:,u.MODES.index(u.SOLO)]))
    costs.update({"legacy_"+k:v for k,v in phases.items()})
    arms=np.column_stack([choices["four"],choices["local"],original[:,u.MODES.index(u.PEER)]])
    noted=x.source.timestamp()
    suffix,_=g.draw(draw,law,value,CATEGORY,index,people,current,g.CONTINUE)
    stops,_=b.decide(table.policy,prices,suffix[:,:-1])
    first=np.where(arms>=0,stops[np.arange(m.P)[:,None],arms],0)
    check(((first==0)|(first>=m.B+WIDTH-1+7)).all())
    costs["suffix"]=p.interval(noted)
    return np.hstack((first,arms+1)).astype("<u2"),counts,np.hstack((known,suffix)),costs


def run(target):
    start=x.source.timestamp()
    files=identity()
    payload,best,compiler,record=sources()
    number,commit=seed()
    projection,history,(earlier,_,(_,structure,_))=r.sources()
    law=g.tables(projection)
    times={}
    noted=x.source.timestamp()
    with g.library() as (draw,cc),u.a.library() as (compute,response_cc),r.k.library() as (fn,prior_cc),b.c.library() as (dll,risk_cc),l.compiled() as (receiver,worker),t.tree.compiled() as (exe,cxx):
        check(cc==projection["compiler"] and response_cc==history["compiler"])
        check(worker==compiler and prior_cc==structure["compiler"] and risk_cc==earlier["compiler"])
        check(g.endpoints(draw,law)==projection["endpoints"])
        times["build"]=p.interval(noted)
        direct,matrix,times["receiver"]=packet.rebuild(receiver,payload,best)
        check(x.digest(direct)==record["transfers"]["PKM1"]["wire"])
        del direct
        table,profile,times["prepare"]=b.prepare(dll,compute,earlier)
        check(profile==history["profiles"])
        ranks,network,times["communication"]=traffic(draw,law,number,exe)
        whole,colors,codes=sha256(),sha256(),sha256()
        u.relative.cache_clear()
        phases={}
        noted=x.source.timestamp()
        for j in range(N):
            result,counts,observed,clock=panel(draw,law,number,j,table,fn,matrix,ranks[j])
            output=result.tobytes()
            target.write(output)
            whole.update(output)
            codes.update(observed.tobytes())
            colors.update(counts.tobytes())
            for name,cost in clock.items():
                phases.setdefault(name,Counter()).update(cost)
            if (j+1)%256==0:
                print(j+1,N,round(p.interval(noted)["wall"]/1e9,2),file=sys.stderr,flush=True)
        times["total"]=p.interval(noted)
        times["phases"]=phases
    check(colors.hexdigest()==network["counts"] and files==identity() and seed()[1]==commit)
    times["all"]=p.interval(start)
    return dict(files=files,seed=commit,tree=cxx,thresholds=list(packet.wire.CUTS),batch=WIDTH,
                network=network,lookup=best["lookup"],panels=N,devices=N*m.P,events=N*m.P*m.N,
                columns=["four","local","full","four_arm","local_arm","full_arm"],
                observations=codes.hexdigest(),choices=whole.hexdigest(),bytes=N*m.P*12),times


if __name__=="__main__":
    with Path(sys.argv[2]).open("xb") as data:
        result,clock=run(data)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
