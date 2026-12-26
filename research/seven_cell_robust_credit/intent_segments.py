"""Separate diagnostic only. Keep input, ledger and deadline checks for the instrumented build."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from intent_compare import sample
from intent_host import masks,ROW,acknowledged
from intent_load import STRICT,usage
from stack_load import controller
from sense_prepare import HERE,put,digest,check,pin

MARKED="c43ca28f373eb082abe1ea433920a24baf0dba4aae4f331fc8886e6d09677513"
PHASES=["admit","prepare","execute","confirm","ledger","check"]


def parse(path):
    readings=[line.split() for line in path.read_text().splitlines()]
    check([t[0] for t in readings]==["start","boot","open"]+PHASES*17+["shutdown"],"order")
    totals=Counter()
    cpus=Counter()
    detail=[]
    for i,((_,a,b),(k,x,y)) in enumerate(zip(readings[:-1],readings[1:],strict=True)):
        wall=int(x)-int(a)
        cpu=int(y)-int(b)
        check(min(wall,cpu)>=0,"monotone clock")
        suffix=""
        if k in PHASES:
            suffix="_first" if i<8 else "_tasks"
            if k=="admit":
                detail.append([0,0])
            detail[-1][0]+=wall
            detail[-1][1]+=cpu
        totals[k+suffix]+=wall
        cpus[k+suffix]+=cpu
    check(len(detail)==17,"initial + 16 tasks")
    return totals,cpus,detail


def measure(root,binary,src,mode):
    check(digest(src)==MARKED,"test")
    initial=controller()
    if mode=="strict":
        check(all(initial[k]==v for k,v in STRICT.items()),"limits")
    data=[masks(root,d,"c") for d in range(2)]
    choices=json.loads((HERE/"intent_live.json").read_bytes())["result"]["validation"]["selected"]
    samples=[]
    image=digest(binary)
    for expected in sample(root):
        index=expected["batch"]
        parts=[]
        for i in range(index*8,index*8+8):
            for d in (0,1):
                old=data[d][i]
                k=choices[d]
                parts.append(ROW.pack(d,1,k,1,i,old[0],old[k],old[3]))
        raw=b"".join(parts)
        check(pin(raw)==expected["inputs"],"inputs")
        with tempfile.TemporaryDirectory(dir=root) as temp:
            folder=Path(temp)
            put(folder/"cases",raw)
            env=dict(os.environ,HEPTA_TEST_INTENT_FOLDER=temp)
            start_cpu=usage()
            start=time.monotonic_ns()
            done=subprocess.run([binary,"--exact","signed_set_outcome","--test-threads=1"],
                                timeout=100,capture_output=True,env=env)
            check(done.returncode==0 and b"1 passed" in done.stdout,"completed")
            answer=(folder/"receipt").read_bytes()
            q=sum(v[3] for v in acknowledged(raw,answer))
            wall=time.monotonic_ns()-start
            cpu=usage()-start_cpu
            check(q==expected["correct"] and pin(answer)==expected["receipt"],"fixed readback")
            times,ticks,detail=parse(folder/"timing")
            external=wall-sum(times.values())
            check(external>=0,"envelope")
            samples.append(dict(**expected,wall_ns=wall,children_ns=cpu,other_ns=external,segments_ns=times,
                                scope_us=ticks,per_task_ns_us=detail,timed_out=wall>4000000000))
    final=controller()
    check(image==digest(binary) and digest(src)==MARKED,"unchanged binaries")
    if mode=="strict":
        check(all(final[k]==v for k,v in STRICT.items()),"final limits")
    return dict(mode=mode,source=digest(Path(__file__)),fixture=MARKED,program=image,initial=initial,final=final,
                samples=samples,qualification=False)


if __name__=="__main__":
    binary,source,root,out=map(Path,sys.argv[1:5])
    mode=sys.argv[5]
    check(mode in ("strict","standard"),"name")
    result=measure(root,binary,source,mode)
    put(out,(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(dict(report=digest(out),count=len(result["samples"]),size=out.stat().st_size)))
