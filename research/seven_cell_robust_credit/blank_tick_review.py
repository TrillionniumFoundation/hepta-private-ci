"""Reconcile per-process tick samples with both peer histories and cgroup totals."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from sample_calendar import check,wire
from sample_contract import synthetic
from sample_review import audit


def check_ticks(rec,frame,ids):
    check(frame["clock"]==100)
    check(set(ids)==set(frame["entries"])==set(frame["record"]))
    check(all(re.fullmatch("[0-9a-f]{64}",x) for x in frame["record"].values()))
    check(type(rec["images"]) is bool)
    phases=[("prep","preparing"),("prep","prepared")] if rec["images"] else []
    for stage in "ABC":
        steps=["start","fixture","attached","decision"]
        if stage!="A":
            steps.append(stage)
        steps+=["label","dispatched","memory","observed"]
        phases.extend((stage,n) for n in steps)
    phases.extend([("end","closed"),("end","recovered")])
    check(frame["stages"]==[k for stage,k in phases])
    histogram=defaultdict(int)
    detail=[[0]*4 for p in phases]
    for sample in frame["entries"].values():
        prev=[0]*4
        check(len(sample)==len(detail))
        for i,mark in enumerate(sample):
            check(len(mark)==4)
            for j,x in enumerate(mark):
                check(type(x) is int and x>=prev[j])
                step=x-prev[j]
                detail[i][j]+=step
                histogram[phases[i][1]]+=step
            prev=mark
    use=rec["status"]["actor"]
    begin=use["before"][1]
    finish=use["after"]
    group=finish["usage_usec"]-begin["usage_usec"]
    profile=frame["profiles"]
    for stage in ("B","C","end"):
        check(profile[stage]["pids.events"]=="max 0")
        check(int(profile[stage]["pids.peak"])<=finish["pids.peak"]<=256)
    check(int(profile["end"]["memory.peak"])<=finish["memory.peak"]<=2**31)
    check(finish["memory.swap.peak"]==0)
    cpu=dict(row.split() for row in profile["end"]["cpu.stat"].splitlines())
    check(begin["usage_usec"]<=int(cpu["usage_usec"])<=finish["usage_usec"])
    check(cpu["nr_bursts"]=="0")
    delta=group-10000*sum(histogram.values())
    wall=[x[2] for x in rec["marks"]]
    return dict(ticks=dict(histogram),per_step=detail,actor_us=group,unattributed_us=delta,
                memory=finish["memory.peak"],tasks=finish["pids.peak"],
                sqlx=[profile[k].get("sqlx",0) for k in ("B","C")],
                phase_ns=[wall[i+1]-wall[i] for i in (0,2,4)],
                elapsed_ns=rec["elapsed_ns"],total_ns=rec["total_ns"])


def review(path):
    raw=path.read_bytes()
    row=json.loads(raw)
    rec=row["controller"]
    ix=rec["ix"]
    check(ix in (3,4) and rec["program"]=="codex_hepta_agentd-4fea2822e538115e")
    check(rec["package"]=="Sk32Measure" and rec["complete"])
    data=synthetic(ix)
    status=audit(rec,row["actor"].encode(),row["scorer"].encode(),data)
    check(len(status["rows"])==len(data))
    stats=check_ticks(rec,row["account"],status["rows"])
    check(len(status["invalid"])==12)
    return dict(images=rec["images"],source=sha256(raw).hexdigest(),channel=rec["channel"],rows=len(data),
                refused=status["invalid"],counts=stats)


if __name__=="__main__":
    sys.stdout.buffer.write(wire([review(Path(n)) for n in sys.argv[1:]]))
