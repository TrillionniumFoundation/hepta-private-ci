"""Freeze placement using only source zero as the recipient. Source tags and prior data are public."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import optimum as o
from ..student_teacher_treeroute import run as live
from prefix import root

w,d,b,prior,check=live.w,live.d,live.b,live.prior,live.check
s=prior.s.s
a=prior.a
HERE=Path(__file__).parent
MOVE=w.DEVICES*(2*w.HEADER.size+w.DEVICES)
FILES=("PLAN.md","__init__.py","optimum.py","test_optimum.py","train.py","test_train.py",
       "../student_teacher_treeroute/run.py","../student_teacher_treeroute/bounds.py",
       "../student_teacher_treeroute/results.json","../student_teacher_treecert/wire.py",
       "../student_teacher_treecert/measure.py")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def dataset(repo):
    public=json.loads((live.HERE/"results.json").read_bytes())
    check(public["files"]==live.identity() and public["paths"]["original"]["bytes"]["switch_out"]==MOVE)
    cases,_,_=s.r.material(repo)
    blocks,slots=prior.fixtures(*s.matched(cases))
    workers={i:w.Owner(i,payload) for i,payload in blocks.items()}
    return blocks,workers,slots


def changes(workers,slots,only):
    chosen=[]
    for index,(src,k,donor) in enumerate(prior.schedule(),start=1):
        if src not in only or k==w.VOID:
            continue
        owner=slots[k]
        meta=w.CACHED,index,src,k,donor,owner,0
        stats,mask=workers[owner].evaluate(meta,b"")
        check(mask==w.bit(owner))
        chosen.append((owner,live.fee(stats)))
    check(len(chosen)==216*len(only))
    return chosen


def records(front):
    return [dict(intercept=value,slope=slope,maximum=m,level=t,at=str(start),order=root(order))
            for value,slope,m,t,order,start in front]


def select(batch,slots):
    weights=Counter()
    for i,v in batch:
        weights[i]+=v
    front,proof=o.scan(batch)
    controls={"original":d.ORIGINAL,"slots":b.by_weight(Counter(slots)),"history":b.by_weight(weights)}
    results={}
    for rho in b.RADII:
        for count in (1,2):
            # One fresh remap plus return. One-block design and two-block size projection.
            amount,order=o.choose(batch,front,rho,count,2*MOVE)
            tag=f"{count}x/{rho}"
            controls[tag]=order
            results[tag]=str(amount)
    data=dict(costs=root(batch),count=len(batch),proof=proof,front=records(front),
              predicted=results,policies={k:root(v) for k,v in controls.items()},
              unique=len(set(controls.values())),transfer_price=2*MOVE)
    return controls,data


def run(repo):
    start=a.tick()
    files=identity()
    material=dataset(repo)
    _,workers,slots=material
    batch=changes(workers,slots,(0,))
    setup=a.elapsed(start)
    stamp=a.tick()
    controls,report=select(batch,slots)
    check(files==identity())
    return dict(files=files,**report),(material,batch,controls),dict(
        source=setup,select=a.elapsed(stamp),total=a.elapsed(start))


if __name__=="__main__":
    result,_,times=run(Path(sys.argv[2]))
    s.m.p.emit(result,times,Path(sys.argv[1]))
