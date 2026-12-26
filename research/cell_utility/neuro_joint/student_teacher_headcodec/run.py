"""Framed local replay after head training. Sender fixtures contain no task test data."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
from socket import socketpair
import subprocess
import sys
import zlib

import numpy as np

from . import codec
from ..student_teacher_headfusion import transfer as prior

m,op,counts=prior.m,prior.op,prior.counts

s,c,z,check=m.s,m.c,m.z,m.check
w=s.w
CLOCK=s.clock
HEADER=w.HEADER.size
SPECS=("head","statistics")


def exchange(k,method,route,payload,mode):
    check(payload.dtype==np.dtype(("<i4","<i2")[method]))
    check(payload.shape==(len(route),(z.N,w.SIZE)[method]) and len(route)==k+432)
    check(tuple(route[:k])==tuple(range(k)))
    stamp=CLOCK.now()
    links=[]
    jobs=[]
    with ExitStack() as stack:
        for i in range(k):
            down,up=socketpair()
            stack.enter_context(down)
            down.settimeout(90)
            with up:
                job=stack.enter_context(subprocess.Popen([sys.executable,"-B","-I","-S",
                   str(Path(codec.__file__)),str(i+1),str(up.fileno()),str(method),str(mode)],pass_fds=(up.fileno(),),
                   stdin=subprocess.PIPE,stdout=subprocess.PIPE))
            # On interruption, close the parent channel before waiting for children.
            stack.callback(down.close)
            jobs.append(job)
            link=w.Link(down,True)
            links.append(link)
            with job.stdin as f:
                f.write(payload[route==i].tobytes())
        for link in links:
            check(w.readn(link.channel,1)==b"R")
        ready=CLOCK.timing(stamp)
        state=[codec.Receiver(i+1,method,mode) for i in range(k)]
        rows=[]
        cold=None
        tick=CLOCK.now()
        for j,i in enumerate(route):
            if j==k:
                cold=CLOCK.timing(tick)
                tick=CLOCK.now()
            link=links[i]
            cmd=codec.command(state[i].sequence,method,int(i)+1)
            link.send(cmd)
            tag,body,mask=link.receive()
            rows.append(state[i].take(tag,body,mask))
        cycle=CLOCK.timing(tick)
        tick=CLOCK.now()
        for link in links:
            link.send(w.STOP)
        logs=[]
        for job in jobs:
            check(job.wait(timeout=90)==0)
            logs.append(json.loads(job.stdout.read()))
        shutdown=CLOCK.timing(tick)
    wall=CLOCK.timing(stamp)
    replies=[u["bills"] for u in logs]
    sends=[link.totals for link in links]
    raw=b"".join(rows)
    check(raw==payload.tobytes() and len(raw)==sum(u["size"] for u in logs))
    boot=counts(sends,replies,w.category(op(0,k,0,method)))
    step=counts(sends,replies,w.category(op(k,k,0,method)))
    stop=sum(t[w.category(w.STOP)]["total"] for t in sends)
    check(boot["frames"]==k*2 and step["frames"]==864 and stop==HEADER*k)
    summary=dict(cold=boot["both"],step=step["both"],
                 tags=[sum(row["tags"].get(str(i),0) for row in logs) for i in range(5)],
                 uncompressed=len(raw)+HEADER*(3*k+864)+k,stop=stop,ready=k,staging=len(raw),workers=k,
                 frames=2*(k+432)+k,stream=sha256(raw).hexdigest(),
                 transferred=k+boot["both"]+step["both"]+stop)
    timing=dict(ready=ready,cold=cold,updates=cycle,shutdown=shutdown,all=wall,
                encoder_ns=sum(u["encode"] for u in logs),sender_cpu_ns=sum(u["total"] for u in logs))
    return np.frombuffer(raw,dtype=payload.dtype).reshape(payload.shape),summary,timing


def run(repo,source,archive,reference):
    start=CLOCK.now()
    selection=json.loads((m.HERE/"selection.json").read_bytes())
    base=json.loads((m.HERE/"transfer.json").read_bytes())
    check(selection["files"]==m.files() and selection["actions"]==base["archive"])
    edits,workers,slots,_,groups=m.lock(repo,source,archive,reference)
    load=CLOCK.timing(start)
    results={}
    costs={}
    for k in c.SIZES:
        data,where,heads,weights=m.examples(k,workers,slots,edits,groups[k])
        results[k]={}
        costs[k]={}
        for method in range(2) if k in (1,4,12) else (1,0):
            name=SPECS[method]
            payload=(heads,data)[method]
            known=base["cohorts"][str(k)][name]
            rows=results[k][name]={}
            timings=costs[k][name]={}
            for mode in (range(4) if k in (1,4,12) else reversed(range(4))):
                messages,report,timing=exchange(k,method,where,payload,mode)
                begin=CLOCK.now()
                digest=prior.decode(k,method,where,messages,weights)
                timing["decode"]=CLOCK.timing(begin)
                check(digest==known["reconstructed"] and report["stream"]==known["stream"])
                rows[codec.MODES[mode]]=report
                timings[codec.MODES[mode]]=timing
            current,empty,difference,adaptive=[rows[key]["transferred"] for key in codec.MODES]
            check(current==known["transferred"] and rows["base"]["uncompressed"]>=current>=empty)
            check(adaptive<=min(empty,difference))
            check(not method or difference==empty)
    return dict(archive=selection["actions"],header=HEADER,zlib=zlib.ZLIB_RUNTIME_VERSION,
                cohorts=results),dict(setup=load,cohorts=costs,total=CLOCK.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
