"""Protocol scoring on a frozen selected-stream file. Standard library only, no network."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys
from paired import need,coverage,report

ROOT=Path(__file__).resolve().parent
TABLE=ROOT.with_name("causal_blind_grid_20261229")
GRID="150ed7195a5b7791530016e109f2b2aaf37b3cb4aea119bdbc2e26246d678e7e"
OBSERVATION={"id","head_sha","created_at","updated_at","conclusion"}
ROW={"order","repo","status","workflow","history","targets"}
A="2026-11-01T00:00:00Z"
B="2026-12-01T00:00:00Z"
C="2026-12-28T00:00:00Z"
D="2026-12-29T00:00:00Z"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify_table():
    raw=(TABLE/"FORECAST.sha256").read_bytes()
    need(sha(raw)==GRID,"second commitment")
    for name in ("FORECAST.sha256","DESIGN.sha256"):
        for line in (TABLE/name).read_text().splitlines():
            digest,file=line.split("  ")
            need(Path(file).name==file and sha((TABLE/file).read_bytes())==digest,"pinned input")
    sys.path.insert(0,str(TABLE))
    import verify_grid
    verify_grid.check_all()
    return json.loads((TABLE/"ROSTER.json").read_bytes())["repositories"],verify_grid.outputs()


def unique_keys(pairs):
    obj=dict(pairs)
    need(len(obj)==len(pairs),"ambiguous JSON")
    return obj


def positive(x):
    return type(x) is int and x>0


def valid_time(x):
    need(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",x),"UTC time")
    datetime.strptime(x,"%Y-%m-%dT%H:%M:%SZ")


def validate(stream,window,seen,commits):
    start,stop,close=(A,B,B) if window=="history" else (B,C,D)
    need(type(stream) is list and len(stream)<=(200 if window=="history" else 24),"stream length")
    previous=None
    for rec in stream:
        need(type(rec) is dict and set(rec)==OBSERVATION,"event keys")
        i=rec["id"]
        h=rec["head_sha"]
        need(positive(i) and i not in seen,"duplicate run")
        need(type(h) is str and re.fullmatch("[0-9a-f]{40}",h) and h not in commits,"commit duplication")
        c,u=rec["created_at"],rec["updated_at"]
        valid_time(c)
        valid_time(u)
        need(start<=c<stop and c<=u<close,"time fence")
        key=(c,i)
        need(previous is None or previous<key,"creation order")
        need(rec["conclusion"] in ("success","failure"),"missing binary label")
        previous=key
        seen.add(i)
        commits.add(h)


def targets(history,rows):
    known=history[:]
    for target in rows:
        visible=[r for r in known if r["updated_at"]<target["created_at"]]
        visible.sort(key=lambda r:(r["updated_at"],r["id"]))
        need(len(visible)>=8,"warmup")
        tail=visible[-8:]
        word=0
        for r in tail:
            word=2*word+int(r["conclusion"]=="success")
        yield word,int(target["conclusion"]=="success"),[r["id"] for r in tail]
        known.append(target)


def screen(panel,roster):
    need(type(panel) is list and len(panel)==len(roster)==48,"full enrollment")
    seen=set()
    scoring={}
    audit=[]
    groups={}
    positions=Counter()
    for number,(row,record) in enumerate(zip(panel,roster,strict=True),1):
        need(type(row) is dict and set(row)==ROW,"repository fields")
        need(positive(row["order"]) and row["order"]==number==record["order"]
             and row["repo"]==record["repo"],"repository identity")
        k=row["status"]
        need(k in ("ok","ineligible","unknown"),"status")
        wf=row["workflow"]
        need(wf is None or positive(wf),"workflow id")
        history,ys=row["history"],row["targets"]
        commits=set()
        validate(history,"history",seen,commits)
        validate(ys,"targets",seen,commits)
        if k=="ok":
            need(positive(wf) and len(history)>=8,"eligibility")
        else:
            need(not ys,"no outcomes for unknown/ineligible source")
        if k=="ineligible":
            need(len(history)<8,"ineligible history")
        positions[k]+=1
        seq=list(targets(history,ys))
        xs=[(x,y) for x,y,_ in seq]
        if xs:
            scoring[number]=xs
        s=record["stratum"]
        groups.setdefault(s,[])
        groups[s].append(number)
        provenance=[[event["id"],v,w] for event,(v,_,w) in zip(ys,seq,strict=True)]
        audit.append(dict(order=number,status=k,stratum=s,history=len(history),targets=len(xs),
                 successes=sum(y for _,y in xs),failures=sum(1-y for _,y in xs),
                 words="".join(f"{x:02x}" for x,_ in xs),
                 ordered_run_and_context_digest=sha(json.dumps(provenance,separators=(",",":")).encode())))
    counters={k:positions[k] for k in ("ok","unknown","ineligible")}
    counters.update(with_targets=len(scoring),ok_without_targets=positions["ok"]-len(scoring),
                    retained_records=len(seen),distinct_prefixes=len({x for a in scoring.values() for x,_ in a}))
    strata={}
    for s,numbers in groups.items():
        stats=coverage({i:scoring[i] for i in numbers if i in scoring})
        del stats["sufficient"]
        stats.update(enrolled=len(numbers))
        strata[s]=stats
    return scoring,dict(stage=counters,repositories=audit,strata=strata)


def execute(raw,roster,grid):
    data,source=screen(json.loads(raw,object_pairs_hook=unique_keys),roster)
    result=report(data,grid)
    cells=result.pop("cells")
    result.update(input_sha256=sha(raw),forecasts=GRID,screened_input=True,
                  stage=source["stage"],strata=source["strata"])
    return {"SUMMARY.json":result,"INDEX.json":source["repositories"],
            **{f"CELL_{k}.json":val for k,val in cells.items()}}


def emit(dest,payload):
    dest.mkdir(mode=0o700)
    checks=[]
    for name,value in payload.items():
        encoded=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        with (dest/name).open("xb") as f:
            f.write(encoded)
        checks.append(sha(encoded)+"  "+name+"\n")
    raw="".join(checks).encode()
    with (dest/"RESULTS.sha256").open("xb") as f:
        f.write(raw)
    print("RESULTS.sha256",sha(raw))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--new",required=True,type=Path)
    args=p.parse_args()
    raw=args.input.read_bytes()
    need(sha(raw)==args.sha256,"sealed input digest")
    output=execute(raw,*verify_table())
    emit(args.new,output)
    print(json.dumps(output["SUMMARY.json"],sort_keys=True))
