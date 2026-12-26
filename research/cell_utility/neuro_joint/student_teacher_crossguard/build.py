"""Compile conservative supplements on the frozen public population. Do not open sampled files."""
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from . import guard as g
from ..student_teacher_crossmix import independent as sim

check=g.check
HERE=Path(__file__).parent
ORIGIN=HERE.parent/"student_teacher_crossmix"
FILES=("PLAN.md","__init__.py","guard.py","build.py","test_guard.py",
       "../student_teacher_crossmix/models.json","../student_teacher_crossmix/verified.json",
       "../student_teacher_crossmix/audit.json","../student_teacher_crossmix/independent.py")
ANCHOR="012"


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def catalogs():
    original=json.loads((ORIGIN/"audit.json").read_bytes())
    ordered=[]
    sizes=[]
    keys=set()
    for n,name in ((4,"equipment"),(5,"library")):
        tables,bill=sim.events(n)
        for k,layer in enumerate(tables):
            digest,records=sim.decode(n,layer)
            check(digest==original["counts"][name]["variants"][k]["digest"])
            ordered.append(records)
            sizes.append(bill["mass"])
            keys.update(records)
    denominator=lcm(*sizes)
    x=[]
    base=[]
    mass=[]
    for data in sorted(keys):
        raw=np.frombuffer(data,dtype="u1").reshape(7,85)
        vote=g.attribute(raw)
        weights=np.zeros((4,8),np.int64)
        for j,records in enumerate(ordered):
            if data in records:
                counts,rule=records[data]
                check(vote==rule)
                weights[j]=counts*(denominator//sizes[j])
        x.append(raw)
        base.append(vote)
        mass.append(weights)
    mass=np.array(mass)
    check((mass.sum(axis=(0,2))==denominator).all())
    return np.array(x,np.int64),np.array(base),mass,denominator


def place(x,base,mass,head,levels):
    body=np.array(head,dtype="<i4").tobytes()
    check(len(body)==1360)
    coefficients=g.compiled(np.frombuffer(body,dtype="<i4").reshape(4,85).astype(np.int64))
    picks=(x@coefficients.T).argmax(axis=1)
    actions=np.column_stack([base,picks])
    indices=list(zip(*(g.keys(row,tuple(map(int,ids))) for row,ids in zip(x,actions,strict=True)),strict=True))
    prices={}
    frames={}
    for kind in range(levels):
        report,packets=g.describe(indices[kind],actions,mass,kind)
        prices[g.TYPES[kind]]=report
        frames[g.TYPES[kind]]=packets
    # Only the unconstrained mixture and labeled oracle are monotone under refinement.
    for i in range(levels-1):
        first,second=(prices[g.TYPES[j]] for j in (i,i+1))
        check(first["codes"]<=second["codes"])
        check(sum(first["methods"]["common"]["gain"])<=sum(second["methods"]["common"]["gain"]))
        check(sum(first["fully_labeled"])<=sum(second["fully_labeled"]))
    return prices,body,frames


def tick():
    return process_time_ns(),perf_counter_ns()


def elapsed(start):
    return [x-y for x,y in zip(tick(),start,strict=True)]


def evaluate():
    start=tick()
    identity=files()
    models=json.loads((ORIGIN/"models.json").read_bytes())["models"]
    check(json.loads((ORIGIN/"verified.json").read_bytes())["models"]==
          identity["../student_teacher_crossmix/models.json"])
    x,base,mass,n=catalogs()
    default=mass[np.arange(len(x)),:,base].sum(axis=0)
    times=dict(prepare=elapsed(start))
    placement={}
    for tag,one in sorted(models.items()):
        stamp=tick()
        study,heads,frames=place(x,base,mass,one["full"],5 if tag==ANCHOR else 4)
        placement[tag]=dict(table=study,heads=sha256(heads).hexdigest())
        times[tag]=elapsed(stamp)
    check(len(placement)==27 and identity==files())
    times["total"]=elapsed(start)
    return dict(files=identity,placement=placement,baseline=default.tolist(),matrix_count=len(x),
                common_denominator=n,mixed_denominator=4*n,anchor=ANCHOR),times


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,clocks=evaluate()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
