"""Three mirrored runs. Remove old state on restart or retain it across eight identical blocks."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

import numpy as np

from . import core as c

s,check=c.s,c.check
PASSES=6
BLOCKS=8
FIELDS=("events","changed","final_rank","added_rank","growths","first_pass","after_growth",
        "cold_retry","exact","inverse_reset","invalid","hits","entries","state","peak")
FILES=("__init__.py","PLAN.md","core.py","grow.cc","run.py","test_core.py",
       "../student_teacher_onlinefit/stream.json","../student_teacher_onlinefit/native.py",
       "../student_teacher_onlinefit/kernel.cc")
SCOPES=("reset","retain")


def files():
    return {k:sha256((c.HERE/k).read_bytes()).hexdigest() for k in FILES}


def protocol(retained,block):
    if not block or not retained:
        yield "boot",0,1
    yield "forward",1,217
    yield "reverse",217,433


def trial(lib,mode,retained,edits,tables,save):
    state=None
    stamps=[]
    pieces={}
    details={}
    signatures=[]
    try:
        for block in range(BLOCKS):
            costs=[]
            if not retained or not block:
                start=c.tick()
                state=lib.start_model(c.MODES.index(mode))
                check(bool(state))
                costs.append(c.elapsed(start))
            for label,a,b in protocol(retained,block):
                info,extra,elapsed=c.section(lib,state,edits[a:b],tables[a:b],block>0 and retained)
                costs.append(elapsed)
                if save is not None:
                    save.write(c.reduce_output(info))
                signatures.append(c.fingerprint(info,extra))
                if block<=1:
                    tag=f"{block}/{label}"
                    details[tag]=c.traits(info,extra)
                    pieces[tag]=[list(elapsed),info["cpu"].sum(axis=0).tolist(),
                                 info["wall"].sum(axis=0).tolist()]
            if not retained or block==BLOCKS-1:
                stamp=c.tick()
                lib.finish_model(state)
                state=None
                costs.append(c.elapsed(stamp))
            stamps.append([sum(row) for row in zip(*costs,strict=True)])
    finally:
        if state:
            lib.finish_model(state)
    if not retained:
        check(signatures==signatures[:3]*BLOCKS)
    return dict(trace=s.t.root(signatures),stages=details),dict(blocks=stamps,pieces=pieces)


def summarize(samples):
    grid=np.asarray([v["blocks"] for v in samples],dtype=np.int64)
    check(grid.shape==(PASSES,BLOCKS,2))
    detail={}
    for name in samples[0]["pieces"]:
        def mid(part):
            return [median(vals) for vals in zip(*(v["pieces"][name][part] for v in samples),strict=True)]
        detail[name]=[mid(i) for i in range(3)]
    return dict(cpu=grid[:,:,0].tolist(),wall=grid[:,:,1].tolist(),median_parts=detail)


def main(source,target):
    start=s.clock.now()
    identity=files()
    edits,tables=s.load(source)
    prior=s.clock.timing(start)
    variants=[(mode,scope) for mode in c.MODES for scope in SCOPES]
    results={}
    timings=defaultdict(list)
    with TemporaryDirectory() as folder:
        begin=s.clock.now()
        library,build=c.build(Path(folder))
        synthetic=c.exercise(library)
        preparing=s.clock.timing(begin)
        begin=s.clock.now()
        with target.open("xb") as output:
            for repeat in range(PASSES):
                for mode,scope in variants[::(-1 if repeat%2 else 1)]:
                    key=f"{mode}/{scope}"
                    data,elapsed=trial(library,mode,scope=="retain",edits,tables,
                                      output if repeat==0 else None)
                    check(results.setdefault(key,data)==data)
                    timings[key].append(elapsed)
    duration=s.clock.timing(begin)
    payload=target.read_bytes()
    expected=2*BLOCKS*(s.COUNT-1)+BLOCKS+1
    check(len(payload)==len(c.MODES)*expected*c.SUFFIX.itemsize and identity==files())
    return dict(files=identity,build=build,blocks=BLOCKS,repeats=PASSES,
                archive=sha256(payload).hexdigest(),bytes=len(payload),fields=FIELDS,
                synthetic=synthetic,measurements=results),dict(restore=prior,compile_test=preparing,
                experiments=duration,parts=c.n.PARTS,methods={k:summarize(v) for k,v in timings.items()},
                total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    report,stats=main(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as output:
        print(json.dumps(stats,sort_keys=True,separators=(",",":")),file=output)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
