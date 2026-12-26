"""Solve and freeze proposals before the separate scoring and interval auditor."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import core as c

b,m,check=c.b,c.m,c.check
HERE=Path(__file__).parent
DATA=HERE.parent/"student_teacher_headminimum"
LENGTH=433
PASSES=6
ARCHIVE=np.dtype([("effective","<i8",(85,)),("record","<i8",(8,))])
FILES=("PLAN.md","__init__.py","core.py","run.py","test_core.py","../student_teacher_headminimum/branch.json",
       "../student_teacher_headminimum/check_branch.json","../student_teacher_onlinefit/oracle.json",
       "../student_teacher_headvisible/bound.json")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def inputs(reference):
    truth=json.loads((HERE.parent/"student_teacher_onlinefit/oracle.json").read_bytes())
    data=reference.read_bytes()
    check(sha256(data).hexdigest()==truth["target"])
    q=np.frombuffer(data,dtype="<i4").reshape(LENGTH,c.WIDTH).astype(np.int64)
    check(max(abs(q.flatten()))<=c.CAP and np.array_equal(q,q[::-1]) and np.array_equal(q[0],q[216]))
    return q


def direction(mode):
    verified=json.loads((DATA/"check_branch.json").read_bytes())[mode]
    frozen=json.loads((DATA/"branch.json").read_bytes())[mode]
    q=np.zeros(85,dtype=np.int64)
    for i,w in frozen["head"]:
        q[i]=w
    check(verified["upper"]==verified["lower"]==np.count_nonzero(q)==11 and abs(q).max()<=3)
    return q


def keys_for(cases,mode):
    return [pair for n in (1,2,3) for pair in sorted(b.assemble(cases[mode,n]).items())]


def summary(facts):
    first,stable,limit,reset,count,distance,largest,penalty=facts.T
    valid=first>=0
    check(np.array_equal(facts,facts[::-1]))
    return dict(records=len(first),success=int(valid.sum()),fallback=int(reset.sum()),
                nonmonotone=int(((first!=stable)&valid).sum()),permanent=int((stable>=0).sum()),
                step_range=[int(first[valid].min(initial=c.INF)),int(first[valid].max(initial=-1))] if valid.any() else [],
                modified=int(count.sum()),total_l1=int(distance.sum()),largest=int(largest.max()),
                extra=int((penalty>0).sum()))


def run(repo,reference,archive):
    inputs_hash=files()
    stamp=c.tick()
    q=inputs(reference)
    cases=b.groups(repo)
    setup=c.time_since(stamp)
    reports={}
    costs={}
    with archive.open("xb") as f:
        for mode in m.MODES:
            start=c.tick()
            d=direction(mode)
            keys=keys_for(cases,mode)
            systems=[c.constraints(keys,d,explicit) for explicit in (False,True)]
            table=c.time_since(start)
            output=np.empty((5,len(q)),dtype=ARCHIVE)
            ticks={name:[] for name in c.METHODS}
            for j in range(PASSES):
                for name in c.METHODS[::(-1 if j%2 else 1)]:
                    jx=c.METHODS.index(name)
                    effective,stats,clock=c.solve(q,d,systems[int(jx>=3)],name)
                    ticks[name].append(clock)
                    if not j:
                        output[jx]["effective"]=effective
                        output[jx]["record"]=stats
                    else:
                        check(np.array_equal(effective,output[jx]["effective"]))
                        check(np.array_equal(stats,output[jx]["record"]))
            f.write(output.tobytes())
            reports[mode]=dict(keys=len(keys),pairs=[len(sys[0]) for sys in systems],
                    costs={name:summary(out["record"]) for name,out in zip(c.METHODS,output,strict=True)})
            costs[mode]=dict(compile=table,methods=ticks)
    check(files()==inputs_hash)
    return dict(files=inputs_hash,methods=c.METHODS,fields=c.FIELDS,modes=reports,
                digest=sha256(archive.read_bytes()).hexdigest()),dict(
                setup=setup,total=c.time_since(stamp),phases=c.CLOCKS,units=("cpu_ns","wall_ns"),modes=costs)


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
