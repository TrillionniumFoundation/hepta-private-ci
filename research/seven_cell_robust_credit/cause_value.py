"""Reconstruct eight task assignments, generate the score service input or audit its returns."""
import json
from pathlib import Path
import sys

from cause_sources import MODE,PLAN,fixed,labels,records,tasks
from sense_prepare import check,digest
from withheld_complete import verify


def second_clock(x):
    s = sorted(max(1,abs(v-u)) for u,v in zip(x[:167],x[1:168],strict=True))[83]
    def quant(d):
        return min(128,(s+32*abs(d))//(2*s))
    def loss(d):
        return min(1024,quant(d)**2//4)
    active = [None]*8
    final = [None]*8
    for t in range(168,len(x)-1):
        section = (((t-167)*8)-1)//(len(x)-169)
        end = 168+(section+1)*(len(x)-169)//8
        if t<end-1:
            final[section] = t
            if active[section] is None and quant(x[t-1]-x[t-2])>=16:
                active[section] = t
    at = [m if m is not None else v for m,v in zip(active,final,strict=True)]
    check(len(at)==8 and None not in at,"eight times")
    results = [loss(x[t+1]-x[t-1])-loss(x[t+1]-x[t])-64 for t in at]
    return dict(orders=at,gains=results,fallback=[z is None for z in active])


def assign(mode,repo):
    cases = []
    for meta,x in records(mode,repo):
        row = tasks(x)
        check(second_clock(x)==row,"task rule")
        cases.append(dict(name=meta["label"],oid=meta["oid"],**row))
    check(len(cases)==7,"coverage")
    return cases


def prepare(mode,repo,folder):
    folder.mkdir(mode=0o700)
    cases = assign(mode,repo)
    sheets = {}
    for k in range(4):
        answers = [labels(e,k) for e in cases]
        f = folder/f"outcomes{k}.json"
        with f.open("x") as file:
            file.write(json.dumps(answers,separators=(",",":"))+"\n")
        sheets[k] = digest(f)
    return dict(plan=PLAN,mode=mode,files=sheets,inputs=fixed(),cases=cases)


def judge(repo,bundle,folder):
    cases = assign(MODE,repo)
    info = json.loads(bundle.read_bytes())
    check(info["plan"]==PLAN and info["cases"]==cases and info["mode"]==MODE and info["inputs"]==fixed(),"tasks")
    outcomes = []
    scores = {}
    for k in range(4):
        answers = [labels(e,k) for e in cases]
        f = folder/f"outcomes{k}.json"
        check(digest(f)==info["files"][str(k)] and json.loads(f.read_bytes())==answers,"labels")
        raw = (folder/f"agentd{k}.json").read_bytes()
        verification = verify(raw,answers)
        values = []
        for row,actual in zip(cases,json.loads(raw)["records"],strict=True):
            action = actual["recovered"][1]
            g = row["gains"][-1]
            values.append(action*g-64*k)
        scores[k] = values
        outcomes.append(dict(k=k,verification=verification,net=sum(values),values=values))
    gains = [a-b for a,b in zip(scores[3],scores[0],strict=True)]
    buy = sum(c["gains"][-1] for c in cases)
    wins = sum(v>0 for v in gains)
    passed = wins>=4 and sum(scores[3])>max(0,buy,sum(scores[0]))
    return dict(plan=PLAN,source=digest(bundle),results=outcomes,always_buy=buy,
                wins=wins,difference=gains,passed=passed)


if __name__=="__main__":
    if sys.argv[1]=="judge":
        out = judge(*map(Path,sys.argv[2:]))
    else:
        out = prepare(sys.argv[1],*map(Path,sys.argv[2:]))
    print(json.dumps(out,sort_keys=True,indent=2))
