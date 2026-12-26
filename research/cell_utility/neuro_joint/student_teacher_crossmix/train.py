"""Exhaust the 3**3 matched-budget cube. No sampled evaluation data enter this module."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from ..student_teacher_crosscell import train as z

u,check,cell=z.u,z.check,z.cell
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","train.py","test_train.py")
TAGS=tuple("".join(x) for x in product("012",repeat=3))
ANCHORS={key:"".join(map(str,u.badges(key))) for key in u.CONFIG}


def files():
    return {**{"mix/"+k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
            **{"source/"+k:sha256((u.HERE/k).read_bytes()).hexdigest()
               for k in (*z.FILES,"models.json","verified.json")}}


def worker(stdin,stdout,stderr):
    # Identical codecs and owner omissions to the original. One process per Cell for all 27 trials.
    clocks=[]
    for _ in TAGS:
        packet,_=cell.receive(stdin)
        tick=u.now()
        rows=cell.decode(packet)
        moments=u.moment(rows)
        heads,tracker=u.fit(moments)
        train=u.elapsed(tick)
        cell.send(stdout,cell.pack32(moments)+cell.pack32(heads)+bytes(tracker))
        raw,_=cell.receive(stdin)
        tick=u.now()
        w=np.frombuffer(raw,dtype="<i4").reshape(25,4,85).astype(np.int64)
        scores,digest=u.validation(rows,w)
        clocks.append([train,u.elapsed(tick)])
        cell.send(stdout,cell.pack32(scores)+digest)
    check(stdin.read(1)==b"")
    print(json.dumps(clocks),file=stderr)


def assemble(slices,tag):
    check(tag in TAGS)
    return [slices[u.CONFIG[int(v)]][j] for j,v in enumerate(tag)]


def payload(record):
    # Inference costs at a single caller. One fixed-width model per selected branch if pre-combined.
    masks=record["route"]
    width=4*u.N
    local=set(j for k in masks for j in range(3) if k&(1<<j))
    heads=len(local)+int(0 in masks)
    # Compile each active path into a Q24 score vector. Keep original route ids as a four-byte selector.
    branches=u.heads(np.array(record["full"],np.int64))
    unique=sorted(set(masks))
    compiled=branches[unique]
    packet=bytes(masks)+cell.pack32(compiled)
    # Raw coordinator layout and raw input bytes are for comparison with compressed measurement.
    check(len(packet)==4+width*len(unique))
    raw=[72*2+617*86,3*(cell.MOMENT+cell.HEAD+2),3*4*cell.HEAD,3*(36*4+32)]
    return dict(raw=raw,all_heads_plus_gate=4+4*width,required_heads_plus_gate=4+heads*width,
                compiled=len(packet),compiled_sha256=sha256(packet).hexdigest(),
                scalar_answers_signed64_per_mask=[8*max(1,k.bit_count())*7 for k in masks])


def run(repo):
    now=u.now()
    identity=files()
    slices=u.material(repo)
    base=json.loads((u.HERE/"models.json").read_bytes())
    check(base["files"]==z.files())
    clock=dict(prepare=u.elapsed(now))
    start=u.now()
    cmd=[sys.executable,"-B","-m","neuro_joint.student_teacher_crossmix.train","--cell"]
    procs=[subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE) for _ in range(3)]
    clock["launch"]=u.elapsed(start)
    models={}
    fees={}
    try:
        for tag in TAGS:
            group=assemble(slices,tag)
            check(sum(len(block) for cell_rows in group for _,block in cell_rows)==617)
            check(sum((1,4,11).index(len(block))+1 for rows in group for _,block in rows)==187)
            models[tag],clock[tag]=z.learn(procs,group)
            fees[tag]=payload(models[tag])
        for p in procs:
            p.stdin.close()
        clock["children"]=[]
        for p in procs:
            log=p.stderr.read()
            check(p.wait()==0 and p.stdout.read(1)==b"")
            clock["children"].append(json.loads(log))
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
            p.wait()
            for pipe in (p.stdin,p.stdout,p.stderr):
                pipe.close()
    for key,tag in ANCHORS.items():
        check(models[tag]==base["models"][key])
    check(identity==files())
    clock["total"]=u.elapsed(now)
    return dict(models=models,fees=fees,anchors=ANCHORS,wire=base["wire"],files=identity),clock


if __name__=="__main__":
    if sys.argv[1:]==["--cell"]:
        worker(sys.stdin.buffer,sys.stdout.buffer,sys.stderr)
    else:
        check(len(sys.argv)==3)
        u.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
