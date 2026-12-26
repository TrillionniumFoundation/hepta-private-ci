"""Recompute the predeclared paired timings and bind the order, the actual quotas and the response identities."""
from itertools import permutations
import json
from pathlib import Path
from statistics import median
import sys
from sense_prepare import HERE,check,digest,dump,pin
from stack_load import SIZE,TAGS,PLAN,generate
from stack_host import descriptor

REQUIRED={"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}


def one(data,strict):
    check(data["plan"]==PLAN==digest(HERE/"STACK_PLAN.md"),"protocol")
    check(data["source"]==digest(HERE/"stack_load.py"),"loader code")
    check(data["admission"]==descriptor()["lock"],"distribution")
    check(data["strict"]==strict,"quota class")
    if strict:
        for point in ["start","end"]:
            sampled=data[point]
            check(all(sampled.get(k)==v for k,v in REQUIRED.items()),"applied limits")
    ref=pin(dump([generate(i)[2] for i in range(1,SIZE+1)]))
    times=data["results"]
    check([r["tag"] for r in times]==[t for seq in permutations(TAGS) for t in seq],"crossover sequence")
    for i in times:
        values=i["response_ns"]
        check(len(values)==SIZE and min(values)>0 and i["wall_ns"]>=max(values),"response clock")
        check(i["exit_tail_ns"]==i["wall_ns"]-max(values) and i["setup_ns"]>=0,"time coverage")
        check(i["late"]==sum(x>4000000000 for x in values) and i["truth"]==ref,"deadline or identity")
    report={}
    tracks={}
    for tag in TAGS:
        rows=[x for x in times if x["tag"]==tag]
        walls=tracks[tag]=[r["wall_ns"] for r in rows]
        durations=sorted(a for r in rows for a in r["response_ns"])
        count=len(durations)
        report[tag]=dict(batches=len(rows),requests=count,late=sum(r["late"] for r in rows),
                         wall_median_ns=median(walls),wall_max_ns=max(walls),
                         p95_ns=durations[(count*95+99)//100-1],max_response_ns=max(durations),
                         over_budget_batches=sum(t>4000000000 for t in walls),
                         median_with_setup_ns=median(r["wall_ns"]+r["setup_ns"] for r in rows))
    pairs={}
    for tag in TAGS[1:]:
        ratios=[s/t for s,t in zip(tracks["separate"],tracks[tag],strict=True)]
        pairs[tag]=dict(faster=sum(r>1 for r in ratios),median_speedup=round(median(ratios),4))
    return dict(summary=report,versus_separate=pairs,files=data["files"],quotas_verified=strict,trace=ref)


def run(local,remote):
    full={}
    for name,path,strict in (("other",local,False),("restricted",remote,True)):
        raw=path.read_bytes()
        q=json.loads(raw)
        check(raw==dump(q),"noncanonical summary")
        limited=one(q,strict)
        full[name]=dict(**limited,source=pin(raw))
    return dict(results=full,checker=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
