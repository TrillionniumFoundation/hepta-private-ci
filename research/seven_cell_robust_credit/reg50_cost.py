"""Validate cold processes against pre-C choices and independently reconstructed outputs."""
import json
from pathlib import Path
from statistics import median
import sys

from lineage_source import check,digest,wire
from reg50_score import LOCK

ORDER=("ENR","ERN","NER","NRE","REN","RNE")
MODES={"E":"E","N":"new","R":"reset"}


def verify(lock,score,review,result):
    answers={(r["site"],r["g"]):r for r in score}
    check(set(result)==set(MODES))
    for mode,tag in MODES.items():
        arm=result[mode]
        check(arm["mode"]==mode and len(arm["seals"])==24)
        seen=set()
        for s,g,j,calls,reads,trace,state,n,forecast,loss,archive in arm["seals"]:
            check((s,g) not in seen)
            seen.add((s,g))
            r=lock[s][g-1]
            check(r["site"]==s and r["g"]==g and r["roots"][tag]==j)
            check(r["paid"]["external" if mode=="E" else "new"]==[calls,reads])
            check(trace==digest(r["actual" if mode=="E" else "questions"]))
            if mode=="E":
                check(state is None)
            else:
                step=r["proposals"][tag]
                check(state==[r["audit"]["exit"] if mode=="N" else digest([]),
                              digest(r["audit"]["last"]),[step[k] for k in ("j","x","endpoint")]])
            check([forecast,archive]==review["ledger"][s+str(g)]["ENR".index(mode)])
            a=answers[s,g]
            check(n==a["n"] and loss==a["loss"].get(tag,0))
        check(seen==set(answers))


def meter(data):
    rows=data["runs"]
    check(len(rows)==36)
    series={k:[] for k in MODES}
    for i,order in enumerate((*ORDER,*reversed(ORDER))):
        group=rows[3*i:3*i+3]
        check("".join(k for k,r in group)==order)
        for k,r in group:
            phase=r["timing"]
            check(set(phase)=={"input","fit","setup","query","update","output"})
            obs=dict(cpu_us=r["user"]+r["system"],wall_ns=r["wall"],peak_kib=r["peak"],
                     core_ns=sum(phase[t][0] for t in ("fit","query","update","output")),
                     input_ns=phase["input"][0],setup_ns=phase["setup"][0])
            check(all(type(v) is int and v>0 for v in obs.values()))
            series[k].append(obs)
    levels={k:{t:median([v[t] for v in group]) for t in group[0]} for k,group in series.items()}
    rel={}
    for baseline in ("E","R"):
        rel[baseline]={}
        for t in ("cpu_us","wall_ns","peak_kib","core_ns"):
            v=[a[t]/b[t] for a,b in zip(series["N"],series[baseline],strict=True)]
            rel[baseline][t]=dict(median=median(v),low=min(v),high=max(v),wins=sum(x<1 for x in v))
    return dict(medians=levels,paired=rel,passed={k:all(d[t]["median"]<=1 for t in
                ("cpu_us","wall_ns","peak_kib")) for k,d in rel.items()})


PHASES=("fit","query","update","output")


def warm(records,expected):
    work={k:[] for k in "ENR"}
    runs=records["runs"]
    check(len(runs)==36 and records["outputs"]==expected)
    for i,order in enumerate((*ORDER,*reversed(ORDER))):
        group=runs[3*i:3*i+3]
        check("".join(k for k,t in group)==order)
        for k,t in group:
            check(set(t)==set(PHASES) and all(len(pair)==2 for pair in t.values()))
            cpu,wall=map(sum,zip(*t.values(),strict=True))
            check(min(cpu,wall)>0)
            work[k].append([cpu,wall,*[t[h][0] for h in PHASES]])
    per_arm={k:list(map(median,zip(*vs,strict=True))) for k,vs in work.items()}
    ratios={}
    for k in "ER":
        sums=[]
        for j in (0,1):
            v=[n[j]/baseline[j] for n,baseline in zip(work["N"],work[k],strict=True)]
            sums.append(dict(median=median(v),wins=sum(x<1 for x in v),
                             low=min(v),high=max(v),leave=max(median(v[:i]+v[i+1:]) for i in range(len(v)))))
        ratios[k]=sums
    return dict(digest=digest(records),per_arm=per_arm,ratios=ratios)


def run(root,hosts):
    def read(f):
        return json.loads((root/f).read_bytes())
    lock=read("reg50_lock.json")
    score=read("reg50_rows.json")
    result=read("reg50_results.json")
    review=read("reg50_review.json")
    check(digest(result)==review["results"] and digest(lock)==review["lock"]==result["lock"]==LOCK)
    check(result["files"]["reg50_rows.json"]==[len(wire(score)),digest(score)])
    table={}
    for f,(length,hashed) in lock["files"].items():
        if f.startswith("reg50_"):
            data=read(f)
            check(digest(data)==hashed and length==len(wire(data)))
            table[data[0]["site"]]=data
    check(len(table)==6)
    queries=all(v["paid"]["within"] for values in table.values() for v in values)
    check(queries==lock["within"])
    result={}
    pins=[]
    features=set()
    check(len(hosts)==2)
    for key,f in zip(("R","P"),hosts,strict=True):
        data=read(f)
        verify(table,score,review,data["results"])
        pins.append(digest(data["results"]))
        result[key]=meter(data)
        resident=read(f"reg50_warm_{key.lower()}.json")
        features.add(resident["inputs"])
        result[key].update(digest=digest(data),cpu=data["cpu"],warm=warm(resident,pins[-1]))
    check(pins[0]==pins[1] and len(features)==1)
    within=all(s["passed"]["E"] for s in result.values())
    fast=all(t['median']<=1 for v in result.values() for t in v['warm']['ratios']['E'])
    return dict(hosts=result,output=pins[0],queries=queries,processes=within,
                inputs=features.pop(),resident=fast,joint=queries and within and fast)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),sys.argv[2:])))
