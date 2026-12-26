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

from . import choose as m

s,c,z,check=m.s,m.c,m.z,m.check
w=s.w
CLOCK=s.clock
HEADER=w.HEADER.size
SPECS=("head","statistics")


def op(j,k,i,method):
    return (w.CACHED,j+1,method,w.VOID if j<k else 0,0,int(i)+1,0)


def counts(writes,reads,key):
    def total(counters,column):
        return sum(record.get(key,{}).get(column,0) for record in counters)
    n=total(writes,"frames")
    check(n==total(reads,"frames") and n*HEADER==total(writes,"total"))
    a=total(reads,"payload")
    check(n*HEADER+a==total(reads,"total"))
    return dict(frames=2*n,both=2*n*HEADER+a,requests=n*HEADER,replies=n*HEADER+a,
                compressed=total(reads,"compressed"),raw=total(reads,"raw"),payload=a,
                largest=max(item[key]["max_frame"] for item in reads if key in item))


def exchange(k,method,route,payload):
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
                   str(m.HERE/"peer.py"),str(i+1),str(up.fileno()),str(method)],pass_fds=(up.fileno(),),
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
        rows=[]
        cold=None
        tick=CLOCK.now()
        for j,i in enumerate(route):
            if j==k:
                cold=CLOCK.timing(tick)
                tick=CLOCK.now()
            link=links[i]
            cmd=op(j,k,i,method)
            link.send(cmd)
            tag,body,mask=link.receive()
            check(tag==cmd and mask==w.bit(int(i)+1) and len(body)==payload.shape[1]*payload.itemsize)
            rows.append(body)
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
    check(raw==payload.tobytes() and len(raw)==sum(u["input"] for u in logs))
    boot=counts(sends,replies,w.category(op(0,k,0,method)))
    step=counts(sends,replies,w.category(op(k,k,0,method)))
    stop=sum(t[w.category(w.STOP)]["total"] for t in sends)
    check(boot["frames"]==k*2 and step["frames"]==864 and stop==HEADER*k)
    summary=dict(cold=boot,step=step,stop=stop,ready=k,staging=len(raw),workers=k,
                 frames=2*(k+432)+k,stream=sha256(raw).hexdigest(),
                 transferred=k+boot["both"]+step["both"]+stop)
    timing=dict(ready=ready,cold=cold,updates=cycle,shutdown=shutdown,all=wall,
                sender_cpu_ns=sum(u["send"] for u in logs))
    return np.frombuffer(raw,dtype=payload.dtype).reshape(payload.shape),summary,timing


def decode(k,method,route,messages,weights):
    table=np.zeros((k,messages.shape[1]),dtype=np.int64)
    digest=sha256()
    hdiag=np.diag_indices(z.N)
    for j,who in enumerate(route):
        if not method:
            table[who]=messages[j]
        else:
            table[who]+=messages[j]
        if j<k-1:
            continue
        if method==0:
            fused=np.stack([table.sum(axis=0),weights@table])
            digest.update(fused.astype("<i8").tobytes())
        else:
            h,b=s.unpack(table.sum(axis=0),0)
            h[hdiag]+=4
            digest.update(np.r_[h[s.TRI],b].astype("<i4").tobytes())
    return digest.hexdigest()


def run(repo,source,archive,reference):
    start=CLOCK.now()
    selection=json.loads((m.HERE/"selection.json").read_bytes())
    check(selection["files"]==m.files())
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
            messages,report,timing=exchange(k,method,where,payload)
            begin=CLOCK.now()
            digest=decode(k,method,where,messages,weights)
            timing["decode"]=CLOCK.timing(begin)
            item=selection["cohorts"][str(k)]
            check(item[("weights","system")[method]]==digest)
            results[k][name]=dict(**report,reconstructed=digest)
            costs[k][name]=timing
    return dict(archive=selection["actions"],header=HEADER,zlib=zlib.ZLIB_RUNTIME_VERSION,
                cohorts=results),dict(setup=load,cohorts=costs,total=CLOCK.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
