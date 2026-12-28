"""Rebuild representative transcripts and verify frozen budgets and binary choices."""
import json,sys
from pathlib import Path
from reg72_review import review
from lineage_source import check,wire,digest

def replay(paths):
    results=[]
    for file in paths:
        record=json.loads(Path(file).read_bytes())
        if "scorer" not in record:
            stem=Path(file)
            check(stem.name.endswith("_actor.json") and set(record)=={"relay","actor"})
            mate=stem.with_name(stem.name[:-11]+"_scorer.json")
            record["scorer"]=json.loads(mate.read_bytes())
        r=review(record)
        c=record["relay"]
        check(c["images"] is True and c["variant"] in [0,1])
        check(r["count"]=={6:2,7:8,8:16}[c["ix"]])
        def cpu(host):
            u=c["status"][host]
            return u["after"]["usage_usec"]-u["before"][1]["usage_usec"]
        elapsed=c["elapsed_ns"]
        results.append(dict(label=c["label"],ix=c["ix"],variant=c["variant"],count=r["count"],
            reference=digest(record),relay=c["channel"],verified=r["verified"],refused=r["refused"],
            cpu_us=cpu("actor"),scorer_us=cpu("scorer"),measured_ns=elapsed,start_ns=c["startup_ns"],
            total_ns=c["total_ns"],within=elapsed<=4*10**9,program=c["program"],
            stages=[x[2] for x in c["marks"]],
            task_peak=c["status"]["actor"]["after"]["pids.peak"],
            memory_peak=c["status"]["actor"]["after"]["memory.peak"],
            throttled_us=c["status"]["actor"]["after"]["throttled_usec"]-c["status"]["actor"]["before"][1]["throttled_usec"]))
    return results


def paired():
    mode=(0,1,1,0,1,0,0,1)
    files=["reg96_refpilota.json","reg96_newpilota.json"]+[f"reg96_batch{i}_actor.json" for i in range(8)]
    pilots=replay(files[:2])
    check([row["ix"] for row in pilots]==[6,6] and [row["variant"] for row in pilots]==[0,1])
    runs=replay(files[2:])
    for i,(r,v) in enumerate(zip(runs,mode,strict=True)):
        check(r["ix"]==8 and r["label"]==f"Sk96Batch{i}" and r["variant"]==v and r["count"]==16)
        check(len(set(r["refused"]))==23 and r["scorer_us"]>0 and r["cpu_us"]>0)
        times=r["stages"]
        check(len(times)==8)
        # Relay timestamps only. They include operator and wire time.
        u=[0,times[1],times[3],times[5],times[7],r["measured_ns"]]
        r["parts_ns"]=[b-a for a,b in zip(u[:-1],u[1:],strict=True)]
        r["reply_ns"]=sum(times[j+1]-times[j] for j in (1,3,5))
    compare=("measured_ns","total_ns","cpu_us","scorer_us","throttled_us","task_peak","memory_peak","reply_ns")
    deltas=[]
    for i in range(0,len(runs),2):
        r,t=sorted(runs[i:i+2],key=lambda v:v["variant"])
        deltas.append({key:t[key]-r[key] for key in compare})
    groups=[]
    for v in range(2):
        stream=[r for r in runs if r["variant"]==v]
        check(len(stream)==4)
        groups.append(dict(variant=v,sums={k:sum(r[k] for r in stream) for k in compare},
               worst_ns=max(r["measured_ns"] for r in stream),passed=sum(r["within"] for r in stream),
               parts_ns=[sum(r["parts_ns"][j] for r in stream) for j in range(5)]))
    return dict(pilots=pilots,formal=runs,delta=deltas,groups=groups,deadline_met=groups[1]["passed"]==4)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(paired()))
