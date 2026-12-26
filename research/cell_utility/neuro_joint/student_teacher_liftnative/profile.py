"""Replay bounded integer patches in C++ and compare all original score decisions."""
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_liftedit import compare as c

s,a,p,check=c.s,c.a,c.p,c.check
HERE=Path(__file__).parent
RUNS=64
CC=["g++","-std=c++20","-Wall","-Wextra","-Werror","-ffp-contract=off"]
METHODS=("sparse","cyclic","ridge","reuse")


def inputs(system,examples,heads,repeat):
    check(len(system)==39 and len(examples)==48)
    rows=[[repeat],*([*x,y] for x,y in system)]
    data=[[*vec,e.count,m] for e in examples for vec,m in zip(e.vectors,e.freq,strict=True)]
    rows.extend([[len(data)],*data])
    rows.extend(heads[z] for z in s.NAMES)
    return "".join(" ".join(map(str,row))+"\n" for row in rows).encode()


def build(path,debug):
    flags=["-O1","-fsanitize=undefined","-fno-sanitize-recover=all"] if debug else ["-O3"]
    subprocess.run([*CC,*flags,str(HERE/"edit.cc"),"-o",str(path)],check=True)


def execute(path,data,repeat):
    lines=iter(subprocess.check_output([str(path)],input=data,timeout=120).decode("ascii").splitlines())
    result={}
    timing={}
    for name in s.NAMES:
        result[name]={}
        timing[name]={}
        for label in METHODS:
            key,*values=next(lines).split()
            check(key==label and len(values)==s.WIDTH+14)
            vector=tuple(map(int,values[:s.WIDTH]))
            elapsed=list(map(int,values[s.WIDTH:]))
            check(min(elapsed)>0)
            timing[name][key]={kind:dict(ns=elapsed[j::2],median_ns_per_call=median(elapsed[j::2])/repeat)
                               for j,kind in enumerate(("cpu","wall"))}
            result[name][key]=vector
    check(next(lines,None) is None)
    return result,timing


def numpy(inputs,heads):
    out={}
    times={}
    with c.threadpool_limits(1):
        for name in s.NAMES:
            before=heads[name]
            reference=c.ridge(inputs,before)[0]
            measurements=[]
            for _ in range(7):
                start=a.tick()
                for _ in range(RUNS):
                    check(c.ridge(inputs,before)[0]==reference)
                measurements.append(a.elapsed(start))
            out[name]=reference
            times[name]={key:dict(ns=[t[key] for t in measurements],
                                median_ns_per_call=median(t[key] for t in measurements)/RUNS)
                         for key in ("cpu","wall")}
    return out,times


def replay(repo):
    start=a.tick()
    heads,*_=p.build(repo)
    expected=json.loads((c.f.HERE/"comparison.json").read_bytes())["results"]
    check(tuple(s.NAMES)==("anchor_4","air_4","retail","pooled_4","air_0"))
    times=dict(restore=a.elapsed(start),compiler=subprocess.check_output(
        ["g++","--version"]).decode().splitlines()[0],repetitions=RUNS)
    stamp=a.tick()
    examples,system,proof=s.build()
    data=c.data(examples,system)
    batch=inputs(system,examples,heads,RUNS)
    times["features_and_packet"]=a.elapsed(stamp)
    with TemporaryDirectory() as directory:
        program=Path(directory)/"edit"
        stamp=a.tick()
        build(program,True)
        debug,_=execute(program,inputs(system,examples,heads,1),1)
        times["checked_build_and_run"]=a.elapsed(stamp)
        stamp=a.tick()
        build(program,False)
        times["build"]=a.elapsed(stamp)
        times["executable_bytes"]=program.stat().st_size
        stamp=a.tick()
        actual,times["native"]=execute(program,batch,RUNS)
        times["native_full_process"]=a.elapsed(stamp)
        check(debug==actual)
    pn,times["numpy"]=numpy(data,heads)
    report={}
    for name in s.NAMES:
        row=actual[name]
        check(pn[name]==row["ridge"]==row["reuse"])
        values={}
        for tag,weights in row.items():
            record=c.evaluate(weights,heads[name],examples,system)
            prior=expected[name]["ridge" if tag=="reuse" else tag]
            same=record["model"]==prior["model"]
            check(record["hits"]=={int(n):v for n,v in prior["hits"].items()})
            if tag=="sparse":
                check((record["changed"],record["radius"])==(prior["changed"],prior["radius"]))
            else:
                check(same)
            values[tag]=dict(**record,same_weights=same,same_choices=record["predictions"]==prior["predictions"])
        report[name]=values
    times["total"]=a.elapsed(start)
    return dict(rows=proof["unique"],packet_bytes=len(batch),checked=True,details=report),times


if __name__=="__main__":
    p.emit(*replay(Path(sys.argv[2])),Path(sys.argv[1]))
