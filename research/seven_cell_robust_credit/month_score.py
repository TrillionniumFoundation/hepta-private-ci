"""Separated per-policy forecast verification. No target arrives at a worker before it is due."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import repeat
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from month_prepare import GROUP,prefixes,put
from month_fit import OBSERVED,loss,scale
from month_worker import C,CHUNK,HERE,Month,N,POLICIES,TAIL,check,digest,pin,receive,reference,respond

HIDDEN="bca0121568717079f607ec4bbdf7969e20256c8a80e4fdc3f3233b19fe2a30fe"
DETAIL=struct.Struct("<iIBQ")
ENTRY=struct.Struct("<16s30q")


def materialize(past,hidden,labels,packed):
    first=hidden/"paid.bin"
    targets=labels/"labels.bin"
    check(digest(first)==HIDDEN and targets.stat().st_size==N*8*C,"horizon")
    unique=set()
    public=set()
    keep=bytearray()
    with first.open("rb") as a,targets.open("rb") as b,packed.open("xb") as out:
        for _,history in prefixes(past,OBSERVED):
            secret=receive(a,8)+receive(b,8*C)
            block=struct.pack(f"<{len(history)}q",*history)
            identity=sha256(block+secret).digest()
            public.add(sha256(block).digest())
            keep.append(int(identity not in unique))
            unique.add(identity)
            out.write(scale(history).to_bytes(16,"little")+TAIL.pack(*history[-11:])+secret)
        check(a.read(1)==b.read(1)==b"","no trailing values")
    check(packed.stat().st_size==N*ENTRY.size,"frame")
    return bytes(keep),len(public),digest(targets)


def score_arm(arm,libs,models,packed,keep,dest):
    engine=Month(*libs)
    ordered=sha256()
    proof=sha256()
    pieces=bytearray()
    totals=[0]*(N//GROUP)
    count=errors=distinct=0
    try:
        with tempfile.TemporaryDirectory(prefix="monthly-") as wd,packed.open("rb") as data,subprocess.Popen(
                [sys.executable,"-B","-E","-s","-S",HERE/"month_worker.py",arm,*libs],
                cwd=wd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
            try:
                respond(child.stdin,models)
                for start in range(0,N,CHUNK):
                    a=receive(data,CHUNK*ENTRY.size)
                    raw=list(ENTRY.iter_unpack(a))
                    scales=[int.from_bytes(v[0],"little") for v in raw]
                    x=[v[1:] for v in raw]
                    respond(child.stdin,b"".join(TAIL.pack(*r[:11]) for r in x))
                    paid=[0]*CHUNK
                    loss_sum=[0]*CHUNK
                    score=[0]*CHUNK
                    code=[0]*CHUNK
                    for t in range(11,11+C):
                        routes=receive(child.stdout,CHUNK)
                        check(max(routes)<=3,"proposal")
                        ordered.update(routes)
                        parcel=b"".join(struct.pack("<q",v[t]) for v,r in zip(x,routes,strict=True) if r==3)
                        check(len(parcel)==routes.count(3)*8,"invoice")
                        respond(child.stdin,parcel)
                        answer=receive(child.stdout,CHUNK*8)
                        for i,(r,row,s,(y,)) in enumerate(zip(routes,x,scales,struct.iter_unpack("<q",answer),strict=True)):
                            expected=(row[t-1],row[t-11],row[t-1]+2*(row[t-1]-row[t-2]),row[t])[r]
                            check(y==expected,"policy forecast")
                            prior=loss(row[t+1]-row[t-1],s)
                            actual=loss(row[t+1]-y,s)
                            score[i]+=engine.receipt(prior,actual,r,8*int(r==3))
                            loss_sum[i]+=actual
                            paid[i]+=int(r==3)
                            code[i]|=r<<(2*(t-11))
                        current=b"".join(struct.pack("<q",v[t]) for v in x)
                        respond(child.stdin,current)
                        proof.update(routes+parcel+answer+current)
                    for j,values in enumerate(zip(score,loss_sum,paid,code,strict=True)):
                        pieces+=DETAIL.pack(*values)
                        totals[(start+j)//GROUP]+=values[0]
                        distinct+=keep[start+j]*values[0]
                    count+=sum(paid)
                    errors+=sum(loss_sum)
                child.stdin.close()
                receipt=json.loads(child.stdout.read())
                check(child.wait(timeout=60)==0,"policy exit")
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
    finally:
        engine.close()
    check(receipt==dict(orders=count,routes=ordered.hexdigest(),transcript=proof.hexdigest(),
                        calls={"action":N*C}),"complete delivery")
    check(engine.calls=={"receipt":N*C},"billing")
    put(dest/(arm+".bin"),pieces)
    print("verified",arm,file=sys.stderr,flush=True)
    return dict(**receipt,errors=errors,net=sum(totals),distinct=distinct,groups=totals,
                paid_bytes=count*8,details=pin(pieces))


def run(old,q,m,past,fit,hidden,labels,dest,parallel):
    ref=reference()
    models=(fit/"heads.bin").read_bytes()
    check(pin(models)==ref["models"] and digest(fit/"controls.bin")==ref["weights"],"frozen policy")
    check(1<=parallel<=len(POLICIES),"parallelism")
    dest.mkdir()
    with tempfile.TemporaryDirectory(dir=dest) as private:
        path=Path(private)/"inputs.bin"
        keep,unique,truth=materialize(past,hidden,labels,path)
        with ProcessPoolExecutor(max_workers=parallel) as pool:
            results=pool.map(score_arm,POLICIES,repeat([old,q,m]),repeat(models),repeat(path),repeat(keep),repeat(dest))
            tables=dict(zip(POLICIES,results,strict=True))
    for k,arm in tables.items():
        check(arm["net"]==tables["skip"]["errors"]-arm["errors"]-64*arm["orders"],"total "+k)
    check(tables["after"]["orders"]-tables["before"]["orders"]==ref["reads"],"quota")
    put(dest/"keep.bin",keep)
    return dict(arms=tables,prefixes=unique,distinct=sum(keep),kept=pin(keep),labels=truth,hidden=HIDDEN,
                receipts=N*C*len(POLICIES),source={k:digest(HERE/k) for k in ("month_worker.py","month_score.py")},
                authority=False,simulated=True)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).resolve() for v in sys.argv[1:-1]),int(sys.argv[-1])),sort_keys=True,indent=2))
