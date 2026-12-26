"""Train six matched-budget arms on three isolated local workers, then lock model choices."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from . import cell

u=cell.u
check=u.check
FILES=("PLAN.md","__init__.py","core.py","cell.py","train.py","test_train.py",
       "../student_teacher_lines/lock.json","../student_teacher_onlinefit/stream.json",
       "../student_teacher_objective/ranker.py","../student_teacher_headminimum/branch.json")


def files():
    return {k:sha256((u.HERE/k).read_bytes()).hexdigest() for k in FILES}


def round_trip(procs,packets):
    sent=[cell.send(p.stdin,body) for p,body in zip(procs,packets,strict=True)]
    bodies=[]
    sizes=[]
    for p in procs:
        body,n=cell.receive(p.stdout)
        bodies.append(body)
        sizes.append(n)
    return bodies,sum(sent),sum(sizes)


def learn(proc,records):
    start=u.now()
    replies,boot,statistics=round_trip(proc,[cell.encode(x) for x in records])
    moments,trained,counts=zip(*(cell.unpack_fit(x) for x in replies),strict=True)
    combined=sum(moments)
    pooled,solves=u.fit(combined)
    weights=np.stack((pooled,*trained),axis=1)
    stage1=u.elapsed(start)
    now=u.now()
    panels,download,upload=round_trip(proc,[cell.pack32(weights)]*3)
    heldout=np.zeros((4,9),np.int64)
    hashes=[]
    for body in panels:
        check(len(body)==4*9*4+32)
        votes=np.frombuffer(body[:-32],dtype="<i4").reshape(4,9)
        heldout+=votes
        hashes.append(body[-32:].hex())
    check(heldout[:,0].sum()==72)
    gate,flat=u.route(heldout)
    result=dict(heldout=heldout.tolist(),route=gate,flat=flat,
        votes=hashes,full=weights[-1].tolist(),systems=[solves,*counts],
        fold_digest=sha256(cell.pack32(weights)).hexdigest(),
        archive_digest=sha256(cell.pack32(combined)).hexdigest(),
        bytes=[boot,statistics,download,upload])
    return result,dict(train=stage1,calibration=u.elapsed(now))


def run(repo):
    start=u.now()
    identity=files()
    slices=u.material(repo)
    clocks=dict(prepare=u.elapsed(start))
    start_launch=u.now()
    cmd=[sys.executable,"-B","-m",cell.__name__]
    proc=[subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
          for _ in range(3)]
    clocks["launch"]=u.elapsed(start_launch)
    result={}
    try:
        for key in u.CONFIG:
            result[key],clocks[key]=learn(proc,slices[key])
        for worker in proc:
            worker.stdin.close()
        readings=[]
        for worker in proc:
            body=worker.stderr.read()
            check(worker.wait()==0 and worker.stdout.read(1)==b"")
            readings.append(json.loads(body))
        clocks["children"]=readings
    finally:
        for worker in proc:
            if worker.poll() is None:
                worker.terminate()
            worker.wait()
            for f in (worker.stdin,worker.stdout,worker.stderr):
                f.close()
    check(files()==identity)
    clocks["total"]=u.elapsed(start)
    return dict(files=identity,models=result,
        wire=("bootstrap","moments_and_local_heads","fold_heads","hits_and_receipts"),
        recipes=u.CONFIG,methods=u.RANKINGS),clocks


if __name__=="__main__":
    check(len(sys.argv)==3)
    u.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
