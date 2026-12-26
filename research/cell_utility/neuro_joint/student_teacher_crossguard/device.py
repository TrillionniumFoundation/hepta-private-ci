"""Measure sparse coverage and reads after decoding the signed Q24 head and fixed override pack."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns,process_time_ns
import zlib

import numpy as np

from . import build as b

g,check,ROOT=b.g,b.check,b.HERE
MODES=tuple((kind,rule) for kind in range(5) for rule in ("safe","strict"))
NAMES=["base",*[g.TYPES[i]+"/"+k for i,k in MODES]]


def law():
    record=(ROOT/"audit.json").read_bytes()
    decoded=json.loads(record)
    packed=(ROOT/"models.json").read_bytes()
    check(sha256(packed).hexdigest()==decoded["models"] and decoded["tag"]=="012")
    body=json.loads(packed)
    source=(b.ORIGIN/"models.json").read_bytes()
    check(sha256(source).hexdigest()==body["files"]["../student_teacher_crossmix/models.json"])
    head=json.loads(source)["models"]["012"]["full"]
    physical=np.array(head,dtype="<i4").tobytes()
    meta=body["placement"]["012"]
    check(sha256(physical).hexdigest()==meta["heads"])
    packets={}
    for kind,rule in MODES:
        label=g.TYPES[kind]
        packet=zlib.decompress(b64decode(decoded["zlib_b64"][label][rule],validate=True))
        check(sha256(packet).hexdigest()==meta["table"][label]["methods"][rule]["digest"])
        packets[kind,rule]=packet
    return physical,packets,meta["table"]


def inspect_votes(c,base,ids,kind):
    if kind==1:
        return bytes((c,sum(1<<i for i,v in enumerate(ids) if v==base)))
    check(kind in (2,3))
    merged=c
    labels={}
    for proposal in (base,*ids):
        v=int(proposal)
        merged=8*merged+(labels.setdefault(v,len(labels)) if kind==2 else v)
    return merged.to_bytes(4,"little")


def call(heads,rows,kind,allow):
    answer=bytearray()
    consulted=0
    for x in rows:
        base=g.attribute(x)
        c=g.signature(x)
        if kind==-1:
            answer.append(base)
            continue
        if kind in (0,4):
            code=bytes([c]) if kind==0 else x.tobytes()
            selected=allow.get(code,0)
            if selected:
                consulted+=1
                base=int((x@heads[selected-1]).argmax())
        else:
            votes=(x@heads.T).argmax(axis=0)
            consulted+=8
            selected=allow.get(inspect_votes(c,base,votes,kind),0)
            if selected:
                base=int(votes[selected-1])
        answer.append(base)
    return bytes(answer),consulted


def compile_action(physical,packets,kind,rule):
    values=np.frombuffer(physical,dtype="<i4").reshape(4,85).astype(np.int64)
    heads=g.compiled(values)
    overrides=g.unpack(packets[kind,rule],kind,rule)
    return heads,overrides


def timepoint():
    return process_time_ns(),perf_counter_ns()


def elapsed(start):
    return [x-y for x,y in zip(timepoint(),start,strict=True)]


def run():
    first=timepoint()
    physical,packets,meta=law()
    x,base,mass,total=b.catalogs()
    size=len(x)
    rows=x.astype(np.uint8)
    jobs=[(-1,None),*MODES]
    timers={key:dict(decode=[],answer=[]) for key in NAMES}
    output={}
    for turn in range(6):
        order=list(zip(NAMES,jobs,strict=True))
        if turn%2:
            order.reverse()
        for name,(kind,rule) in order:
            stamp=timepoint()
            heads,allow=(None,{}) if kind==-1 else compile_action(physical,packets,kind,rule)
            timers[name]["decode"].append(elapsed(stamp))
            stamp=timepoint()
            result,count=call(heads,rows,kind,allow)
            timers[name]["answer"].append(elapsed(stamp))
            votes=np.frombuffer(result,dtype=np.uint8)
            check(len(votes)==size and votes.max()<7)
            gained=(mass[np.arange(size),:,votes]-mass[np.arange(size),:,base]).sum(axis=0)
            changed=mass[votes!=base].sum(axis=(0,2))
            if kind!=-1:
                plan=meta[g.TYPES[kind]]["methods"][rule]
                check(gained.tolist()==plan["gain"] and changed.tolist()==plan["switch"])
            else:
                check(np.array_equal(votes,base))
            entry=dict(answer=sha256(result).hexdigest(),raw_bytes=0 if kind==-1 else
                       len(physical)+len(packets[kind,rule]),path_dots=count*7,count=size,
                       gains=gained.tolist(),changes=changed.tolist())
            check(entry==output.setdefault(name,entry))
    for name,clock in timers.items():
        clock["median_us"]={op:[median(v)/1000 for v in zip(*clock[op],strict=True)]
                           for op in ("decode","answer")}
    timers["total"]=elapsed(first)
    return dict(profiles=output,mass=total,audit=sha256((ROOT/"audit.json").read_bytes()).hexdigest()),timers


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,meters=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(meters,indent=2,sort_keys=True),file=f)
    print(json.dumps(result,indent=2,sort_keys=True))
