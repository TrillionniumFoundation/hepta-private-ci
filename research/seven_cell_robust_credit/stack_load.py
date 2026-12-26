"""Fixed 16-way workload. Real checkpoint creation and acknowledgement, fresh cold audit."""
from itertools import permutations
import json
import os
from pathlib import Path
import selectors
import struct
import subprocess
import sys
import tempfile
import time
from sense_prepare import HERE,check,digest,dump,pin,put
from signed_learn import anchor,exchange,path_at,record,UNIT
from stack_host import descriptor
from stack_live import Stack

PLAN="30aaf27e5c87edd0dc38f7738b2cc6227b5e1f380ae3b8c03c60417fb3f42854"
DRIVER="71b580ddaf3e81057b2b9a29c50043b7fbccfd623701c41715ca3a892f8b6a01"
TAGS=("separate","batch","warm")
SIZE=16
REQUEST=struct.Struct("<I32sBq")
NOW=time.monotonic_ns


def generate(subject):
    kind=subject%4
    proposal=0 if kind==3 else 15
    gains=[1 if proposal else -1]*4+[[1,0,0,1],[-1,0,0,-1],[1,0,-1,0],[0]*4][kind]
    scores=sum(gains[4:])
    live=proposal if scores>0 else 0
    chain=anchor(subject)
    prefix=[]
    for i,v in enumerate(gains):
        route=3 if i<4 or proposal else 0
        request=REQUEST.pack(subject,bytes.fromhex(pin(chain)),route,v*UNIT)
        chain+=record(subject,i,route,v*UNIT,pin(chain))
        prefix.append(chain)
    expected=dict(subject=subject,steps=8,head=pin(chain),proposal=proposal,validated=scores,version=live,
                  route=3 if live else 0)
    return prefix,request,expected


def worker(folder,root,warm):
    api=Stack(folder)
    try:
        check(api.inventory==descriptor(),"same assembly")
        if warm:
            print("ready",flush=True)
        read=sys.stdin.buffer.read
        write=sys.stdout.buffer
        while True:
            raw=read(REQUEST.size)
            if not raw:
                return
            subject,head,route,v=REQUEST.unpack(raw)
            req=record(subject,7,route,v,head.hex())
            reply=exchange(api,root/str(subject),subject,7,head.hex(),"append",req)
            write.write(dump(reply))
            write.flush()
    finally:
        api.close()


def audit(folder,root):
    api=Stack(folder)
    try:
        check(api.inventory==descriptor(),"audit admission")
        results=[]
        for i in range(1,SIZE+1):
            expected,_,state=generate(i)
            sub=root/str(i)
            for j,entry in enumerate(expected,1):
                check(path_at(sub,j).read_bytes()==entry,"disk bundle")
            recovered=exchange(api,sub,i,8,state["head"],"read",b"")
            check(recovered==state,"disk recovery")
            results.append(recovered)
        print(pin(dump(results)))
    finally:
        api.close()


def command(mode,folder,root):
    return [sys.executable,"-B","-E","-s","-S",HERE/"stack_load.py",mode,folder,root]


def trial(folder,root,tag):
    root.mkdir(mode=0o700)
    truth={}
    requests=[]
    for i in range(1,SIZE+1):
        prefix,req,truth[i]=generate(i)
        directory=root/str(i)
        directory.mkdir(mode=0o700)
        for j,unit in enumerate(prefix[:-1],1):
            put(path_at(directory,j),unit)
        requests.append(req)
    expected=pin(dump(list(truth.values())))
    launched=[]
    arrivals={}
    def start(mode):
        p=subprocess.Popen(command(mode,folder,root),stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
        launched.append(p)
        return p
    try:
        with selectors.DefaultSelector() as queue:
            initial=NOW()
            if tag=="warm":
                p=start("warm")
                check(p.stdout.readline()==b"ready\n","worker readiness")
            began=NOW()
            frames=requests if tag=="separate" else [b"".join(requests)]
            for frame in frames:
                if tag!="warm":
                    p=start("serve")
                queue.register(p.stdout,selectors.EVENT_READ,bytearray())
                check(p.stdin.write(frame)==len(frame),"request submission")
                p.stdin.close()
            while queue.get_map():
                check(NOW()-began<30*10**9,"stalled service")
                for key,_ in queue.select(.25):
                    data=os.read(key.fd,8192)
                    if not data:
                        check(not key.data,"wire tail")
                        queue.unregister(key.fileobj)
                        continue
                    buf=key.data
                    buf.extend(data)
                    while b"\n" in buf:
                        n=buf.index(10)
                        reply=json.loads(buf[:n])
                        del buf[:n+1]
                        subject=reply["subject"]
                        check(subject not in arrivals and reply==truth[subject],"fresh response")
                        arrivals[subject]=NOW()-began
            for p in launched:
                check(p.wait(timeout=4)==0,"nonzero exit")
            elapsed=NOW()-began
        check(len(arrivals)==SIZE,"lost requests")
        restored=subprocess.check_output(command("audit",folder,root),timeout=15)
        check(restored.decode().strip()==expected,"cold restart")
        values=[arrivals[j] for j in range(1,SIZE+1)]
        return dict(tag=tag,wall_ns=elapsed,setup_ns=began-initial,exit_tail_ns=elapsed-max(values),response_ns=values,
                    late=sum(v>4*10**9 for v in values),truth=expected)
    finally:
        for p in launched:
            if p.poll() is None:
                p.kill()
                p.wait()


def controller():
    root=Path("/sys/fs/cgroup")
    member=Path("/proc/self/cgroup")
    if not member.is_file():
        return {}
    leaf=root/member.read_text().strip().split("::")[-1].lstrip("/")
    if not leaf.is_dir():
        return {}
    names=["cpu.max","memory.max","memory.swap.max","pids.max","memory.peak","pids.peak","memory.swap.peak"]
    info={k:(leaf/k).read_text().strip() for k in names if (leaf/k).is_file()}
    path=leaf/"cpu.stat"
    if path.is_file():
        info["cpu"]={k:int(n) for k,n in (x.split() for x in path.read_text().splitlines())}
    return info


def run(folder,cwd):
    check(digest(HERE/"STACK_PLAN.md")==PLAN and digest(HERE/"stack_host.py")==DRIVER,"experiment identity")
    first=controller()
    strict=all(first.get(k)==v for k,v in [("cpu.max","25000 100000"),("memory.max","2147483648"),
                                           ("memory.swap.max","0"),("pids.max","256")])
    fs=subprocess.check_output(["stat","-f","-c","%T",cwd],text=True).strip()
    results=[]
    with tempfile.TemporaryDirectory(dir=cwd) as tmp:
        for i,seq in enumerate(permutations(TAGS)):
            for tag in seq:
                results.append(trial(folder,Path(tmp)/(str(i)+tag),tag))
    check(len({r["truth"] for r in results})==1,"same result")
    return dict(start=first,end=controller(),strict=strict,files=fs,plan=PLAN,
                source=digest(Path(__file__)),admission=descriptor()["lock"],results=results)


if __name__=="__main__":
    mode=sys.argv[1]
    folder,base=map(lambda t:Path(t).resolve(),sys.argv[2:4])
    if mode=="run":
        out=run(folder,base)
        put(Path(sys.argv[4]),dump(out))
        print(json.dumps(dict(sha=pin(dump(out)),runs=len(out["results"]),strict=out["strict"],
                              max_ns=max(r["wall_ns"] for r in out["results"]))))
    elif mode=="audit":
        audit(folder,base)
    else:
        check(mode in ("warm","serve"),"operation")
        worker(folder,base,mode=="warm")
