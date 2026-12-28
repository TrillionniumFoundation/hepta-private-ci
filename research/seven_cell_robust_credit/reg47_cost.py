"""Validate cold processes against pre-C choices and independently reconstructed outputs."""
import json
from pathlib import Path
from statistics import median
import sys

from lineage_source import check,digest,wire
from reg47_score import LOCK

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
            check(state==(r["audit"]["exit"] if mode=="N" else None))
            check(archive==review["archives"][s+str(g)]["ENR".index(mode)])
            check(forecast==review["output"][s+str(g)]["ENR".index(mode)])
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


def run(root,hosts):
    def read(f):
        return json.loads((root/f).read_bytes())
    lock=read("reg47_lock.json")
    score=read("reg47_full_scores.json")
    result=read("reg47_results.json")
    review=read("reg47_review.json")
    check(digest(result)==review["scores"] and digest(lock)==review["lock"]==result["lock"]==LOCK)
    check(result["files"]["reg47_full_scores.json"]==[len(wire(score)),digest(score)])
    table={}
    for f,(length,hashed) in lock["files"].items():
        if f.startswith("metro_full_"):
            data=read(f)
            check(digest(data)==hashed and length==len(wire(data)))
            table[data[0]["site"]]=data
    check(len(table)==6)
    queries=all(v["paid"]["within"] for values in table.values() for v in values)
    check(queries==lock["within"]["full"])
    result={}
    pins=[]
    check(len(hosts)==2)
    for key,f in zip(("R","P"),hosts,strict=True):
        data=read(f)
        verify(table,score,review,data["results"])
        pins.append(digest(data["results"]))
        result[key]=meter(data)
        result[key].update(digest=digest(data),cpu=data["cpu"])
    check(pins[0]==pins[1])
    within=all(s["passed"]["E"] for s in result.values())
    return dict(hosts=result,output=pins[0],queries=queries,processes=within,
                joint=queries and within)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]),sys.argv[2:])))
