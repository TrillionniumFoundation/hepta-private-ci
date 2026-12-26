"""Open each socketpair once per direction pass. Log actual frames from both endpoints."""
from collections import Counter
from itertools import combinations
import json
from math import ceil
from pathlib import Path
from socket import socketpair
import subprocess
import sys
from time import perf_counter_ns

from . import transport as f

w,p,check=f.w,f.p,f.check


def profile(values):
    ordered=sorted(values)
    return dict(count=len(values),total=sum(values),median=ordered[ceil(len(values)/2)-1],
                p95=ordered[ceil(len(values)*.95)-1],maximum=ordered[-1])


def transaction(sequence,inputs,requests):
    check(sequence[0]==sequence[-1]==0)
    sockets={}
    jobs={}
    timestamps={}
    answers=[]
    logs={0:[[]]}
    ticks=Counter()
    start=perf_counter_ns()
    try:
        for i,j in combinations(p.ALL,2):
            sockets[i,j],sockets[j,i]=socketpair()
        for i in p.IDS:
            fds=[sockets[i,j].fileno() for j in p.ALL if i!=j]
            cmd=[sys.executable,"-B","-I","-S",str(Path(f.__file__).resolve()),str(i),*map(str,fds)]
            task=subprocess.Popen(cmd,pass_fds=fds,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
            jobs[i]=task
            task.stdin.write(inputs[i])
            task.stdin.close()
            task.stdin=None
        channels={}
        for (i,j),ch in sockets.items():
            if not i:
                channels[j]=ch
                ch.settimeout(180)
            else:
                ch.close()
        active=0
        _,kids=f.connect(0,channels,active,logs[0][0])
        for link in kids.values():
            check(w.readn(link.channel,1)==b"R")
        timestamps["boot"]=perf_counter_ns()-start
        for epoch,target in enumerate(sequence):
            metrics={}
            if epoch:
                start=perf_counter_ns()
                msg=(f.MOVE,epoch,0,w.VOID,w.VOID,0,0)
                covered,new=f.remap(0,kids,active,msg,p.WORD.pack(target))
                check(new==target and covered==w.FULL)
                active=target
                logs[0].append([])
                _,kids=f.connect(0,channels,active,logs[0][-1])
                metrics["move"]=perf_counter_ns()-start
            data={}
            summaries=[]
            for cmd in requests:
                tag=w.category(cmd).split("/")[1]
                start=perf_counter_ns()
                raw,bits=f.respond(0,kids,None,active,cmd)
                data.setdefault(tag,[]).append(perf_counter_ns()-start)
                check(bits==(w.FULL if not cmd[5] else w.bit(cmd[5])))
                summaries.append(raw)
            answers.append(summaries)
            metrics.update({key:profile(values) for key,values in data.items()})
            timestamps[str(epoch)]=metrics
        start=perf_counter_ns()
        for link in kids.values():
            link.send(w.STOP)
        for i,task in jobs.items():
            raw,err=task.communicate(timeout=180)
            check(not task.returncode and not err)
            info=json.loads(raw)
            logs[i]=info["events"]
            ticks.update(info["cpu"])
        timestamps["stop"]=perf_counter_ns()-start
        return answers,logs,dict(timestamps=timestamps,peer_cpu=ticks)
    finally:
        for ch in sockets.values():
            ch.close()
        for job in jobs.values():
            if job.poll() is None:
                job.kill()
            job.wait()
