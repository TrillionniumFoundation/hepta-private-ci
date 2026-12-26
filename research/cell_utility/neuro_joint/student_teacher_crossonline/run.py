"""Submit each complete batch before returning one hit bit per algorithm to its device."""
from hashlib import sha256
import json
from pathlib import Path
import socket
import subprocess
import sys
from time import perf_counter_ns,process_time_ns

from . import stream as s

p,check=s.peer,s.check
FILES=("PLAN.md","__init__.py","stream.py","gate.py","peer.py","run.py","replay.py","score.py",
       "test_gate.py","test_host.py","../student_teacher_crossmix/models.json",
       "../student_teacher_crossmix/verified.json","../student_teacher_crossmix/independent.py",
       "../student_teacher_crossmix/audit.json")


def files():
    return {k:sha256((s.HERE/k).read_bytes()).hexdigest() for k in FILES}


def tick():
    return process_time_ns(),perf_counter_ns()


def elapsed(start):
    return [a-b for a,b in zip(tick(),start,strict=True)]


def launch(n):
    pairs=[{} for _ in range(3)]
    for j in range(3):
        for i in range(j):
            pairs[i][j],pairs[j][i]=socket.socketpair(socket.AF_UNIX,socket.SOCK_DGRAM)
    actors=[]
    for d,network in enumerate(pairs):
        ids=tuple(network[j].fileno() for j in sorted(network))
        cmd=[sys.executable,"-B","-m",p.__name__,str(n),str(d),*map(str,ids)]
        proc=subprocess.Popen(cmd,pass_fds=ids,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        actors.append(proc)
    for channels in pairs:
        for channel in channels.values():
            channel.close()
    return actors


def wire(events,actors,stream):
    truth=[]
    for (matrix,target,coin),actor in zip(events,actors,strict=True):
        data=p.INPUT.pack(matrix,coin,1)
        stream.update(data)
        truth.append(target)
        actor.stdin.write(data)
        actor.stdin.flush()
    actions=[agent.stdout.read(len(p.METHODS)) for agent in actors]
    check(all(len(v)==len(p.METHODS) and max(v)<7 for v in actions))
    for target,answered,actor in zip(truth,actions,actors,strict=True):
        reply=bytes([sum((answered[j]==target)<<j for j in p.LIVE)])
        stream.update(answered+reply)
        actor.stdin.write(reply)
        actor.stdin.flush()


def run(dry):
    start=tick()
    seed=s.key(dry)
    n=2 if dry else s.N
    identity=files()
    law=s.distributions()
    model=s.model()
    timers={"setup":elapsed(start)}
    stamp=tick()
    actors=launch(n)
    checksum=sha256()
    logs=[]
    try:
        for actor in actors:
            actor.stdin.write(model)
            actor.stdin.flush()
        gen=0
        for trial in range(n):
            t0=process_time_ns()
            schedules=s.schedules(seed,law,trial)
            gen+=process_time_ns()-t0
            for event_list in schedules:
                for group in zip(*event_list,strict=True):
                    wire(group,actors,checksum)
        for actor in actors:
            actor.stdin.close()
        for actor in actors:
            text=actor.stderr.read()
            check(actor.wait()==0 and actor.stdout.read(1)==b"")
            logs.append(json.loads(text))
        timers["generation_cpu"]=gen
        timers["workers"]=[{k:row[k] for k in ("stages","cache","total")} for row in logs]
    finally:
        for actor in actors:
            if actor.poll() is None:
                actor.terminate()
            actor.wait()
            for channel in (actor.stdin,actor.stdout,actor.stderr):
                channel.close()
    timers["online"]=elapsed(stamp)
    timers["total"]=elapsed(start)
    records=n*3*512*3
    sent=sum(v["sent"] for v in logs)
    check(sent==records*p.FRAME.size*2 and files()==identity)
    return dict(files=identity,seed=sha256(seed).hexdigest(),campaigns=n,
                methods=p.METHODS,schedules=s.SCHEDULES,digest=checksum.hexdigest(),
                workers=[v["digest"] for v in logs],cases=records,decisions=records*len(p.METHODS),
                bytes=dict(model=3*len(model),peer=sent,context=records*p.INPUT.size,
                           reply=records,chosen=records*len(p.METHODS))),timers


def emit(data,clocks,path):
    with path.open("x") as f:
        print(json.dumps(clocks,indent=2,sort_keys=True),file=f)
    print(json.dumps(data,indent=2,sort_keys=True))


if __name__=="__main__":
    check(len(sys.argv)==2 or len(sys.argv)==3 and sys.argv[2]=="--dry")
    emit(*run(len(sys.argv)==3),Path(sys.argv[1]))
