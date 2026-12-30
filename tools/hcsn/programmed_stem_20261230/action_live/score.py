"""Independent paired scoring. No test value is passed to the controller."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import launch,HERE,check
from observe import FILE,MAN,BINARY,sha
from cases import CASES,REJECT
SUBTOTAL=(19,12,27,8,25,54,30,9)


def locked():
    lock=json.loads((HERE/"LOCK.json").read_bytes())
    for name,expected in lock.items():
        check(sha((HERE/name).read_bytes())==expected,"source changed: "+name)
    smoke=json.loads((HERE/"SMOKE.json").read_bytes())
    for item in (FILE,MAN,Path(BINARY)):
        check(sha(item.read_bytes())==smoke["sha256"][item.name],"application changed")
    return smoke


def digest(obj):
    return sha(json.dumps(obj,sort_keys=True,separators=(",",":")).encode())


def ledger(t):
    if t["outcome"]=="refusal":
        check(t["presses"]==0 and not t["events"],"preflight should not click")
        return 0
    check(t.get("reset")==0,"final clear")
    events=t["events"]
    check(events and t["outcome"] in ("result","aborted"),"terminal state")
    if t["outcome"]=="result":
        check(t["value"]==events[-1][2] and events[-1][1]=="=","observed value")
    else:
        check(t["value"] is None,"aborted result leak")
    return 2+events[-1][0]+len(events)


def summarize(d):
    n=len(CASES)
    ids=sorted(map(int,d))
    tests=[i for i in ids if i<n]
    invalid=[i for i in ids if i>=n]
    attempts=[d[str(i)] for i in tests]
    vals=[t.get("value") for t in attempts]
    refused=[i for i,t in zip(tests,attempts) if t["outcome"]=="refusal"]
    abort=[i for i,t in zip(tests,attempts) if t["outcome"]=="aborted"]
    wrong=[i for i,t in zip(tests,attempts) if t["outcome"]=="result" and t["value"]!=CASES[i][1]]
    wrong_gate=[]
    for i,t in zip(tests,attempts):
        expected=CASES[i][2]
        if expected is not None and t.get("branches")!=[[SUBTOTAL[i-12],expected]]:
            wrong_gate.append(i)
    reads=sum(map(ledger,d.values()))
    presses=sum(t["presses"] for t in d.values())
    check(presses==2*reads,"unperturbed input and observation counts")
    return dict(tested=tests,correct=len(tests)-len(refused)-len(abort)-len(wrong),wrong=wrong,
                refusals=refused,aborts=abort,values=vals,branch_miss=wrong_gate,
                negatives=len(invalid),negatives_accepted=[i for i in invalid if d[str(i)]["outcome"]!="refusal"],
                reads=reads,presses=presses,trace_sha256=digest(d))


def study(raw):
    out=[]
    first=raw[0]["trials"]["hia"]
    for part in raw:
        arms=part["trials"]
        p={k:summarize(d) for k,d in arms.items() if d}
        n=len(CASES)+len(REJECT)
        check(all(len(arms[a])==n for a in ("direct","hia")),"incomplete paired set")
        check(sum(t["reads"] for t in p.values())==part["reads"],"lost observations")
        meta={k:v for k,v in part.items() if k!="trials"}
        out.append(dict(**meta,arms=p,
                        direct_differences=[i for i in range(n) if arms["direct"][str(i)]!=arms["hia"][str(i)]],
                        first_window_differences=[i for i in range(n) if first[str(i)]!=arms["hia"][str(i)]]))
    traces=[]
    for i in range(len(CASES)):
        trial=first[str(i)]
        events=trial["events"]
        traces.append([i,"".join(t[1] for t in events),[t[2] for t in events],trial.get("branches")])
    return dict(windows=out,first_hia_observations=traces,raw_sha256=digest(raw))


def faults(raw):
    d=raw["trials"]["hia"]
    same=raw["trials"]["direct"]==d
    check(sum(ledger(t) for a in raw["trials"].values() for t in a.values())==raw["reads"],"fault observation ledger")
    out={k:v for k,v in raw.items() if k!="trials"}
    for arm in raw["trials"]:
        scored={}
        for name,t in raw["trials"][arm].items():
            goal=3 if name.startswith("conditional_") else 5
            scored[name]=[("correct" if t["value"]==goal else "wrong") if t["outcome"]=="result" else t["outcome"],
                          t["value"],t["presses"],t["reasons"],t["branches"]]
        out[arm]=scored
    out["traces"]={k:v["events"] for k,v in d.items()}
    out["identical_direct"]=same
    out["same_three_lcd_values"]=[t[2] for t in d["clean"]["events"][:3]]==[t[2] for t in d["op_hidden"]["events"][:3]]
    out["raw_sha256"]=digest(raw)
    return out


def run(mode):
    check(mode in ("study","faults","smoke"),"mode")
    ref=locked()
    trial=launch(mode)
    if mode=="smoke":
        check(ref==trial,"smoke changed")
        return trial
    return (study if mode=="study" else faults)(trial)


if __name__=="__main__":
    check(len(sys.argv)==2,"use smoke, study or faults")
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=2))
