"""Verify the frozen decision and pair CPU differences by snapshot."""
from pathlib import Path
import json,sys
from lineage_source import wire,digest,check


def read(key):
    return json.loads(Path(key+".json").read_bytes())


def run():
    run=read("reg106_run")
    old=read("reg104_run")
    check(run["source"]==old["reopened"]==digest(old["outputs"]))
    arms=run["arms"]
    check(arms==["exact","parameter","block"] and run["sizes"]==[0,1,6,24,144])
    rounds=run["trials"]
    check(len(rounds)==2 and all(len(x)==48 for x in rounds))
    for turn in rounds:
        for v in turn:
            check(len(v)==3 and all(len(row)==5 and all(type(y) is int and y>0 for y in row) for row in v))
    summary={}
    for j,k in enumerate(arms):
        times=[list(map(sum,zip(*(row[j] for row in turn),strict=True))) for turn in rounds]
        overall=list(map(sum,zip(*times,strict=True)))
        pairs=[sum(t[i][j][0]-t[i][j][4] for t in rounds) for i in range(48)]
        check(sum(pairs)==overall[0]-overall[4])
        summary[k]=dict(turns=times,total=overall,wins=sum(p>0 for p in pairs),
                        worst=sum(pairs)-max(pairs),within=all(p[0]>p[4] for p in times))
    trace=read("reg106_fault")
    check(len(trace)==18 and len(set(row[5] for row in trace))==1)
    seen={}
    for name,event,after,computed,reason,parent,child,n in trace:
        check(name in arms and event in ("revoke","correct","publish") and after in (1,6))
        check(n==6 and parent!=child and len(parent)==len(child)==64)
        stop=(event=="publish" and after==1)
        check(computed==(2 if stop else 6))
        check(reason==("cannot deliver the requested batch" if stop else "snapshot changed before batch release"))
        check(child==seen.setdefault(event,child))
    check(len({tuple(row[:3]) for row in trace})==18 and len(set(seen.values()))==3)
    return dict(summary=summary,faults=len(trace),recoveries=sum(row[-1] for row in trace),
                passed=all(x["within"] for x in summary.values()),receipts=digest([run,trace]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
