"""Custody of the physical records and the admission file belongs to this process."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from receipt_cell import ARMS, HIGH, PROJECTED, TRAIN
from receipt_views import CITIES, NONE, RECORD
from share_core import HERE, W, digest, encode, require, save


def trial(method,year,views,target,model,lib):
    start=time.monotonic_ns()
    args=[sys.executable,"-B","-S",str(HERE/"receipt_cell.py"),method,str(model.resolve()),str(lib.resolve())]
    out=target/(method+".jsonl")
    billed=questions=elapsed=io=0
    trace=sha256()
    with out.open("xb") as fd,subprocess.Popen(args,cwd=target,stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE) as proc:
        def send(data):
            proc.stdin.write(encode(data))
            proc.stdin.flush()
        for city in CITIES:
            features=(views/(city+".input")).read_bytes()
            require(len(features)==3650,"query count")
            with (views/(city+".0")).open("rb",buffering=0) as left, \
                    (views/(city+".1")).open("rb",buffering=0) as right:
                fds=[left.fileno(),right.fileno()]
                for j in range(365):
                    day=date(year,1,1)+timedelta(days=j)
                    base=int(day.strftime("%Y%m%d"))*100
                    for i in range(10):
                        stamp=base+9+i
                        offset=10*j+i
                        k=features[offset]
                        pre=time.monotonic_ns()
                        send([city,stamp,k])
                        ticket=proc.stdout.readline()
                        elapsed+=time.monotonic_ns()-pre
                        name,key,idx,raw,p=json.loads(ticket)
                        require(name==city and key==stamp and -1<=idx<7889 and 0<=p<=W,"choice")
                        trace.update(ticket)
                        questions+=1
                        acquired=[]
                        for side in (int(p>=HIGH),int(p<HIGH)):
                            pre=time.monotonic_ns()
                            record=os.pread(fds[side],16,offset*16)
                            io+=time.monotonic_ns()-pre
                            billed+=1
                            acquired.append(record.hex())
                            tag,q,x=RECORD.unpack(record)
                            require(tag==(b"PMR1" if side else b"PMR0") and q==stamp,"return")
                            trace.update(record)
                            if x!=NONE:
                                require(int(x>=75000)==side,"value")
                                break
                        fd.write(encode([city,stamp,k,idx,raw,p,acquired]))
                        send(acquired)
                        if x==NONE:
                            break
        proc.stdin.close()
        require(not proc.stdout.read() and proc.wait(timeout=60)==0,"child")
    result=dict(trace=trace.hexdigest(),file=digest(out),paid=billed,bytes=16*billed,
                questions=questions,kernels=questions if method in PROJECTED else 0)
    clocks=dict(pid=proc.pid,wall_ns=time.monotonic_ns()-start,choice_pipe_ns=elapsed,pread_ns=io)
    return method,result,clocks


def delivery(mode,views,target,model,lib,jobs,expected):
    require(digest(HERE/"receipt_train.json")==TRAIN and mode in ("B","C","cold"),"stage")
    require(digest(HERE/"joint_read_build.json")==
            "1d1f74f8b210856aee507861ff57e159fd62c7e7f230c7b21299f0d3b9400e10","kernel pin")
    require(digest(lib/"joint_read.so")==json.loads((HERE/"joint_read_build.json").read_bytes())["kernel"]["library"],
            "numeric library")
    if mode=="B":
        require(expected=="none","no prior decision")
        selected=None
        year=2014
    else:
        receipt=HERE/"receipt_selection.json"
        require(digest(receipt)==expected,"B receipt")
        decision=json.loads(receipt.read_bytes())
        require(decision["trained"]==TRAIN and decision["selected"] in ("latest","level","motion"),"B arm")
        selected=decision["selected"]
        year=2015
    arms=[selected] if mode=="cold" else ARMS
    require(1<=jobs<=len(arms),"jobs")
    target.mkdir(mode=0o700)
    start=time.monotonic_ns()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        requests=[pool.submit(trial,name,year,views,target,model,lib) for name in arms]
        evidence=[r.result() for r in requests]
    ledger={name:report for name,report,_ in evidence}
    clock={name:c for name,_,c in evidence}
    require(len({row["pid"] for row in clock.values()})==len(arms),"process owners")
    save(target/"time.json",encode(dict(elapsed_ns=time.monotonic_ns()-start,process=clock,jobs=jobs)))
    return dict(arms=ledger,year=year,selection=expected,chosen=selected,trained=TRAIN)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(delivery(sys.argv[1],*map(Path,sys.argv[2:6]),int(sys.argv[6]),sys.argv[7])))
