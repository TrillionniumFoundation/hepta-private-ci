"""Model-input stream from existing authorized simulation records. No distributed optimizer here."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_teacher_canopy import replay as route

p,w,t,check,clock=route.p,route.w,route.t,route.check,route.clock
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","stream.py","test_stream.py","../student_teacher_canopy/transport.py",
       "../student_teacher_canopy/host.py","../student_teacher_canopy/topology.py",
       "../student_teacher_canopy/replay.py","../student_teacher_treecert/wire.py",
       "../student_teacher_treeroute/run.py","../student_teacher_canopy/selection.json")
Q=1<<24
STEADY=72
COUNT=1+STEADY*6
TRI=np.triu_indices(w.N)


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def requests(slots):
    check(len(slots)==STEADY)
    forward=[(src,k,(src+1)%3) for src in range(3) for k in range(STEADY)]
    backward=[(donor,k,src) for src,k,donor in reversed(forward)]
    return [(w.CACHED,1,0,w.VOID,w.VOID,0,0),*[(w.CACHED,i,src,k,donor,slots[k],0)
             for i,(src,k,donor) in enumerate(forward+backward,2)]]


def sequence(raw):
    check(len(raw)==COUNT*w.GRAM.size)
    edits=np.frombuffer(raw,dtype="<i2").reshape(COUNT,w.SIZE)
    tables=edits.cumsum(axis=0,dtype=np.int64)
    check(int(tables.max())<=32767 and int(tables.min())>=0)
    check(np.array_equal(tables,tables[::-1]) and np.array_equal(tables[0],tables[216]))
    check(np.array_equal(edits[1:217].astype(np.int32),-edits[217:][::-1].astype(np.int32)))
    return edits,tables


def unpack(table,diagonal=4):
    matrix=np.zeros((w.N,w.N),dtype=np.int64)
    matrix[TRI]=table[:-w.N]
    matrix[TRI[::-1]]=matrix[TRI]
    matrix[np.diag_indices_from(matrix)]+=diagonal
    return matrix,table[-w.N:]


def validate(workers,slots,cmds,answers):
    raw=b"".join(answers)
    edits,tables=sequence(raw)
    # Independently sum current complete records, never update the checking sum by delta.
    vectors=np.asarray([[workers[i].moments[k,s] for s in range(3)]
                         for k,i in enumerate(slots)],dtype=np.int32)
    active=[0]*STEADY
    batch=[]
    checkpoints=[]
    slots_arr=np.arange(STEADY)
    for i,cmd in enumerate(cmds):
        op,v,src,k,donor,who,_=cmd
        check(v==i+1 and op==w.CACHED)
        if i:
            check(active[k]==src and slots[k]==who)
            check(np.array_equal(edits[i],vectors[k,donor]-vectors[k,src]))
            batch.append((who,t.live.fee(edits[i])))
            active[k]=donor
        cold=vectors[slots_arr,active].sum(axis=0,dtype=np.int64)
        check(np.array_equal(cold,tables[i]))
        if i%72==0:
            source,=set(active)
            base=[sum(col) for col in zip(*(owner.bases[source] for owner in workers.values()),strict=True)]
            check(np.array_equal(base,cold))
            checkpoints.append([i,source,route.c.m.old.digest(base)])
    check([s for i,s,key in checkpoints]==[0,1,2,0,2,1,0])
    hm=edits[1:,:-w.N].any(axis=1)
    bm=edits[1:,-w.N:].any(axis=1)
    data=dict(records=len(edits),unique=len({row.tobytes() for row in tables.astype("<i2")}),checkpoints=checkpoints,
              gram=int(hm.sum()),rhs=int(bm.sum()),both=int((hm&bm).sum()),
              changed=int((hm|bm).sum()),raw_bytes=len(raw),receipt=sha256(raw).hexdigest())
    return batch,data,raw


def load(path):
    summary=json.loads((HERE/"stream.json").read_bytes())
    check(summary["files"]==identity())
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==summary["receipt"])
    return sequence(raw)


def run(repo,output):
    files=identity()
    start=clock.now()
    blocks,workers,slots=t.dataset(repo)
    cmds=requests(slots)
    prep=clock.timing(start)
    stamp=clock.now()
    answers,logs,events=route.host.transaction([0],blocks,cmds)
    transfer=clock.timing(stamp)
    stamp=clock.now()
    batch,meta,raw=validate(workers,slots,cmds,answers[0])
    _,fees=route.c.charges(workers,batch)
    wanted=route.expected(0,cmds,fees,batch,0,True)
    frames=Counter((i,*entry) for i in p.ALL for entry in logs[i][0])
    check(frames==wanted and max(wanted.values())==1)
    base=sum(e[-1] for e in frames if e[1] and e[2]==1)
    edits=sum(e[-1] for e in frames if e[1] and e[2]>1)
    stop=sum(e[-1] for e in frames if not e[1])
    check(stop==w.HEADER.size*w.DEVICES and identity()==files)
    with output.open("xb") as file:
        file.write(raw)
    report=dict(files=files,**meta,slots=t.root(slots),commands=t.root(cmds),frames=len(frames),
                cold=base,edits=edits,termination=stop,bootstrap=sum(map(len,blocks.values()))+p.N)
    return report,dict(prepare=prep,transfer=transfer,events=events,
                       verify_save=clock.timing(stamp),total=clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
