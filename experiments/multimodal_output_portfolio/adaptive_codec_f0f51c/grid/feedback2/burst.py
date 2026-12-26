"""Constrained 16-client local IPC timing for this small research service."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
from threading import Barrier
import time


ROOT=Path("feedback2")
COUNT=16
CLOCK=time.perf_counter_ns
QUOTA={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
RUNS=3


def cgroup():
    value=Path("/proc/self/cgroup").read_text().strip()
    if not value.startswith("0::/"):
        raise ValueError("cgroup v2")
    group=Path("/sys/fs/cgroup")/value[4:]
    if any((group/k).read_text().strip()!=v for k,v in QUOTA.items()):
        raise ValueError("limits not enforced")
    return group


def exact(channel,n):
    data=bytearray()
    while len(data)<n:
        block=channel.recv(n-len(data))
        if not block:
            raise EOFError("partial delivery")
        data.extend(block)
    return bytes(data)


def burst(seq,worker,log,port):
    import decision
    import packet
    release=[None]
    start=Barrier(COUNT+1,action=lambda:release.__setitem__(0,CLOCK()),timeout=15)
    def client(c,i):
        with c:
            c.settimeout(30)
            start.wait()
            t=CLOCK()
            c.sendall(struct.pack(">I",i))
            sizes=struct.unpack(">4I",exact(c,16))
            if any(n<1 or n>128*1024 for n in sizes):
                raise ValueError("invalid response sizes")
            files=tuple(exact(c,n) for n in sizes)
            done=CLOCK()
            return i,done,done-t,files
    channels=[socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM) for _ in seq]
    count=0
    with ThreadPoolExecutor(max_workers=COUNT) as pool:
        futures=[pool.submit(client,c,i) for (p,c),i in zip(channels,seq,strict=True)]
        start.wait()
        for server,_ in channels:
            with server:
                server.settimeout(30)
                request,=struct.unpack(">I",exact(server,4))
                state,files=log.final(request,worker,port)
                count+=int(state=="reused")
                server.sendall(struct.pack(">4I",*map(len,files))+b"".join(files))
        replies=[f.result() for f in futures]
    # Verify all received packets after the last byte has reached the clients.
    packets={}
    size=0
    for i,_,_,files in replies:
        packet.decode(i%2,files)
        stamp=decision.digest(*files)
        if packets.setdefault(i,stamp)!=stamp:
            raise ArithmeticError("inconsistent duplicate")
        size+=sum(map(len,files))
    end=max(y[1] for y in replies)
    elapsed=end-release[0]
    times=sorted(y[2]/1e6 for y in replies)
    return dict(
        senders=len(seq),unique=len(packets),reused=count,bytes=size,
        batch_ms=elapsed/1e6,median_ms=(times[7]+times[8])/2,tail_ms=times[-1],
        sum_ms=sum(times),under_4s=elapsed<=4_000_000_000,
    ),packets,end


def worker(root,phase,origin,pins):
    arrival=CLOCK()
    group=cgroup()
    import live_joint as service
    import holdout as h
    import study as s
    version,proof,source=pins
    if s.sha(ROOT/"mini.json")!=source:
        raise ValueError("test panel")
    note=h.read(ROOT/"mini.json")
    if note["requests"]!=COUNT:
        raise ValueError("sample size")
    fresh=phase=="fresh"
    g,book,port,log=service.service(ROOT/"mini",note,"17HS_J2",version,proof,root/"inbox.db",fresh)
    held=log.audit()
    ready=CLOCK()
    one,files,served=burst(list(range(COUNT)) if fresh else list(reversed(range(COUNT))),g,log,port)
    mid=log.audit()
    # The second burst re-requests an already committed paid output.
    i=next(i for i,(rule,_) in enumerate(book.assign) if rule>=11)
    purchases=port.attempts
    renders=g.renders
    two,repeated,_=burst([i]*COUNT,g,log,port)
    after=log.audit()
    log.close()
    port.close()
    if (
        one["reused"]!=(0 if fresh else COUNT) or two["reused"]!=COUNT or len(files)!=COUNT
        or mid!=after or repeated!={i:files[i]} or after["outputs"]!=COUNT
        or port.attempts!=purchases or renders!=g.renders or g.renders+one["reused"]!=COUNT
        or fresh and (held["orders"] or purchases!=mid["readings"])
        or not fresh and (purchases or held!=after)
    ):
        raise ArithmeticError("idempotence")
    full=(served-origin)/1e6
    peak={k:int((group/k).read_text()) for k in ("memory.peak","pids.peak","memory.swap.current")}
    counters=dict(row.split() for row in (group/"cpu.stat").read_text().splitlines())
    result=dict(phase=phase,stage=source,trial="17HS_J2",gates=QUOTA,account=after,
                first=one,repeat=two,launch_to_data_ms=full,launch_under_4s=full<=4000,
                interpreter_ms=(arrival-origin)/1.e6,setup_ms=(ready-arrival)/1.e6,
                charged_reads=purchases,renders=renders,reference=g.calls,
                output=g.output_head.counts(),packet=s.digest(files),program=s.sha(__file__),
                source=note["runtime"],peak=peak,usage_usec=int(counters["usage_usec"]),
                throttled_usec=int(counters["throttled_usec"]))
    print(h.save(root/(phase+".json"),result),phase,full,one["batch_ms"],two["batch_ms"],flush=True)


def drive(dest,pins):
    import holdout as h
    if "/" in dest or not dest.isalnum():
        raise ValueError("study name")
    path=ROOT/dest
    path.mkdir(mode=0o700,exist_ok=True)
    result={}
    for i in range(RUNS):
        root=path/str(i)
        root.mkdir(mode=0o700,exist_ok=True)
        pair={}
        for phase in ("fresh","cold"):
            target=root/(phase+".json")
            if not target.exists():
                if phase=="fresh" and (root/"inbox.db").exists():
                    raise FileExistsError("unfinished run")
                cmd=[
                    "systemd-run","--user","--quiet","--collect","--wait","--pipe",
                    "--property=CPUQuota=25%","--property=MemoryMax=2G","--property=MemorySwapMax=0",
                    "--property=TasksMax=256","--property=RuntimeMaxSec=90",
                    "--working-directory="+str(Path.cwd()),"--setenv=PYTHONPATH="+os.environ["PYTHONPATH"],
                    "--setenv=OPENBLAS_NUM_THREADS=1","--setenv=OMP_NUM_THREADS=1",
                    sys.executable,"-B",str(Path(__file__).resolve()),str(root),
                    *pins,"--phase",phase,"--origin",str(CLOCK()),
                ]
                subprocess.run(cmd,timeout=110,check=True)
            pair[phase]=h.read(target)
            if pair[phase]["stage"]!=pins[2] or pair[phase]["program"]!=h.rg.sha(Path(__file__)):
                raise ValueError("study identity")
        for k in ("account","packet","source"):
            if pair["fresh"][k]!=pair["cold"][k]:
                raise ValueError("cold result")
        result[str(i)]=pair
    if len({v["fresh"]["packet"] for v in result.values()})!=1:
        raise ValueError("replicate")
    print(h.save(path/"timings.json",dict(runs=result,policy=pins[0],support=pins[1],
                                           source=pins[2],limits=QUOTA)),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory")
    p.add_argument("pins",nargs=3)
    p.add_argument("--phase",choices=("fresh","cold"))
    p.add_argument("--origin",type=int)
    opts=p.parse_args()
    os.umask(0o077)
    if opts.phase:
        worker(Path(opts.directory),opts.phase,opts.origin,opts.pins)
    else:
        drive(opts.directory,opts.pins)
