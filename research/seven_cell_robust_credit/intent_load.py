"""Measure complete 16-request external availability of six independent controlled Agentd batches."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from time import monotonic_ns
from stack_load import controller
from intent_host import masks,ROW,acknowledged,SOURCE,PANEL
from sense_prepare import HERE,digest,pin,check,put

PLAN="e83011eed16545bcf2b5baa1f15c6f7cb69aafcbaf5befa7439c1b0018aa3953"
EXPECTED="97630cb84bcb197bf7c95f2050d46fc168517fcf7f5adc422acdea5e183cfc39"
STRICT={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}


def usage():
    base=resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((base.ru_utime+base.ru_stime)*1e9)


def attempt(batch,incoming,binary,root):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work=Path(tmp)
        put(work/"cases",incoming)
        env=dict(os.environ,HEPTA_TEST_INTENT_FOLDER=tmp)
        mode=[binary,"--exact","signed_set_outcome","--test-threads=1"]
        initial=controller()
        mark=usage()
        start=monotonic_ns()
        data=None
        value=None
        try:
            trial=subprocess.run(mode,capture_output=True,env=env,timeout=100)
            code=trial.returncode
            if code==0:
                check(b"1 passed" in trial.stdout,"test")
                data=(work/"receipt").read_bytes()
                value=sum(r[3] for r in acknowledged(incoming,data))
        except subprocess.TimeoutExpired:
            code="timeout"
        wall=monotonic_ns()-start
        elapsed=usage()-mark
        final=controller()
        def delta(key):
            return final["cpu"][key]-initial["cpu"][key] if "cpu" in final else None
        return dict(batch=batch,inputs=pin(incoming),code=code,receipt=pin(data) if data is not None else None,
                    n=16,correct=value,available_ns=wall,children_cpu_ns=elapsed,
                    scope_usage_us=delta("usage_usec"),throttled=delta("nr_throttled"),
                    passed=data is not None and wall<=4*10**9)


def run(binary,source,root,strict):
    initial=controller()
    if strict:
        check(all(initial.get(k)==v for k,v in STRICT.items()),"initial cgroup")
    path=HERE/"intent_live.json"
    check(digest(source)==SOURCE and digest(path)==EXPECTED and digest(HERE/"INTENT_LOAD_PLAN.md")==PLAN,"study")
    live=json.loads(path.read_bytes())["result"]
    check(live["validation"]["panel"]==PANEL,"panel")
    selected=live["validation"]["selected"]
    inputs=[masks(root,d,"c") for d in range(2)]
    rows=[]
    for i in range(48):
        for d in range(2):
            b=inputs[d][i]
            rows.append(ROW.pack(d,1,selected[d],1,i,b[0],b[selected[d]],b[3]))
    image=digest(binary)
    batches=[]
    for i in range(6):
        batches.append(attempt(i,b"".join(rows[16*i:16*(i+1)]),binary,root))
    end=controller()
    check(image==digest(binary),"same program")
    if strict:
        check(all(end.get(k)==v for k,v in STRICT.items()),"final cgroup")
    return dict(source=digest(Path(__file__)),plan=PLAN,record=EXPECTED,binary=image,fixture=SOURCE,strict=strict,
                runs=batches,initial=initial,final=end,on_time=sum(b["passed"] for b in batches))


if __name__=="__main__":
    binary,source,root,out=map(Path,sys.argv[1:5])
    check(sys.argv[5] in ("strict","standard"),"mode")
    result=run(binary,source,root,sys.argv[5]=="strict")
    put(out,(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(dict(report=digest(out),batches=result["on_time"],valid=sum(b["code"]==0 for b in result["runs"]),
                          elapsed_ms=[round(b["available_ns"]/1e6) for b in result["runs"]],
                          cpu_ms=[round(b["children_cpu_ns"]/1e6) for b in result["runs"]])))
