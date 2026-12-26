"""Audit a paired, actually executed dispatch trial on four workers."""
from fractions import Fraction as Q
import json
from pathlib import Path
from statistics import median
import sys

import dispatch_fit as f
from dispatch_fit import check,key,wire,w,HERE


def locked():
    return json.loads((HERE/"dispatch_lock.json").read_bytes())


def inspect(slot,data,plan):
    check(data["slot"]==slot and data["phase"]=="serve" and not data["production"])
    parent = plan["records"][slot]
    check(all(data[k]==parent["teacher"][k] for k in ("cpu","python","numpy")))
    report = data["receipt"]
    profile = plan["graph"]["paths"][slot]
    check(report["thresholds"]==profile and report["order"]==list(w.ORDER))
    records = report["log"]
    check(len(records)==144)
    times = [[[0,0] for path in w.ORDER] for j in range(6)]
    selected = [[] for _ in w.ORDER]
    score = [0]*6
    max_loss = cells = 0
    for j,(info,trials,(loss,digest)) in enumerate(records):
        a,b,c,n,d,p = info
        check((a,b,c)==(j//24,(j//8)%3+1,j%8+1))
        check(len(trials)==6 and 0<n<=4095 and 0<d<=257 and 14<=p<=78)
        check(0<=loss<=2**36 and len(bytes.fromhex(digest))==32)
        cells += d*p
        max_loss = max(max_loss,loss)
        for k,q in enumerate(profile):
            selected[k].append(int(q*d>=16*n))
        for rep,row in enumerate(trials):
            check(len(row)==6)
            for k,(action,cpu,wall) in enumerate(row):
                check(action==selected[k][-1] and type(cpu) is int and type(wall) is int
                      and min(cpu,wall)>0)
                times[rep][k][0] += cpu
                times[rep][k][1] += wall
        # Match identical algorithm choices to the same measurements.
        typical = [median(v[k][1] for v in trials) for k in (4,5)]
        for k in range(6):
            score[k] += int(2*typical[selected[k][-1]])
    meters = []
    for k,label in enumerate(w.ORDER):
        values = [str(Q(int(2*median(t[k][i] for t in times)),2)) for i in (0,1)]
        changes = sum(a!=b for a,b in zip(selected[0],selected[k],strict=True))
        saving = [Q(int(2*median(t[k][i]-t[0][i] for t in times)),2) for i in (0,1)]
        extra = parent["metrics"]["cpu"] if k>=3 else 0
        repeats = int(extra//saving[0]+1) if saving[0]>0 else None
        meters.append(dict(label=label,q=profile[k],typical=values,dual=sum(selected[k]),
                           difference=changes,saving=list(map(str,saving)),minimum=repeats,
                           matched=str(Q(score[k]-score[0],2))))
    return dict(source=key(data),head=key([v[-1] for v in records]),times=times,rows=meters,
                coefficients=cells,max_loss=max_loss,passed=all(Q(r["saving"][0])>0 for r in meters[1:]))


def read(path,slot):
    return w.restore(json.loads((path/f"dispatch_run{slot}.json").read_bytes())["compressed"])


def run(path,inputs=None):
    plan = locked()
    check(plan["graph"]==f.select([n["teacher"]["receipt"]["cost"] for n in plan["records"]]))
    reports = []
    for i in range(4):
        data = read(path,i)
        current = inspect(i,data,plan)
        if inputs:
            check(f.checked(data,inputs,i,"serve")==current["head"])
        reports.append(current)
    return dict(devices=reports,passed=all(t["passed"] for t in reports),
                production=False,payment=False)


def collect(folder,dest):
    for slot in range(4):
        text = (folder/f"serve93{slot}.z").read_text("ascii").strip()
        v = dict(compressed=text)
        (dest/f"dispatch_run{slot}.json").write_bytes(wire(v)+b"\n")


if __name__=="__main__":
    args = list(map(Path,sys.argv[1:]))
    print(wire(run(*args)).decode("ascii"))
