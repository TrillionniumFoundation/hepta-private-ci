"""Use only sealed public aggregate receipts. No new samples, predictions or fitted mixtures."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from .certify import require,solve

HERE=Path(__file__).parent
OLD=HERE.parent/"student_teacher_crossstream"
NEW=HERE.parent/"student_teacher_crossdemand"
PATHS=(OLD/"actions.json",OLD/"results.json",NEW/"demand.json",NEW/"matched.json")
MODES=("service_lookup","lookup")
PARTS=("prior","disjoint")
ORDERS=("forward","reverse")
INTENTS=("service_issue","mobile_data_issue","mms_issue")
TEACHERS=("gpt","claude","o4")


def read(paths):
    fees,scores,demand,matched=[json.loads(p.read_bytes()) for p in paths]
    modes={}
    for mode in MODES:
        for part in PARTS:
            courses={}
            for order in ORDERS:
                tag=mode+"/"+order+"/"+part
                for domain in (*INTENTS,"all"):
                    bank={"silent":(0,)*5}
                    for arm,report in (("demand",demand),("matched",matched),("full",scores)):
                        store=report["results" if arm=="full" else "groups"][tag]
                        for i,policy in enumerate(report["models"]):
                            candidate=arm+"/"+policy
                            totals=[store["cells"][t+"/"+domain]["metrics"][i] for t in TEACHERS]
                            value=sum(4*(r[4]+r[5])-r[6] for r in totals)
                            lvl,mask,rule=policy.split("/")
                            if arm=="full":
                                costs=Counter()
                                for d in INTENTS:
                                    if domain in (d,"all"):
                                        invoice=fees["results"][mode+"/"+order+"/"+d]
                                        costs.update(invoice["students"][part+"/"+lvl+"/"+mask])
                                bank[candidate]=(value,costs["read"],costs["body"],0,0)
                            else:
                                require(value==sum(r[16] for r in totals))
                                n,wire,scan,payload,*_=store["load"][domain][i//2]
                                bank[candidate]=(value,n,wire,payload,scan)
                    require(len(bank)==85)
                    courses[order+"/"+domain]=bank
                for name,expected in courses[order+"/all"].items():
                    all_domains=[courses[order+"/"+d][name] for d in INTENTS]
                    require(tuple(map(sum,zip(*all_domains)))==expected)
            modes[mode+"/"+part]=courses
    return modes


def questions():
    for domain in (*INTENTS,"all"):
        options=[k+"/"+domain for k in ORDERS]
        for option in options:
            yield option,[option]
        yield "both/"+domain,options
    yield "both/each",[o+"/"+d for d in INTENTS for o in ORDERS]


def constraints(board,names,policy,spec):
    arm,level,_,rule=policy.split("/")
    rows={}
    for case in names:
        options=board[case]
        for name,rival in options.items():
            if name!="silent":
                variant,key,mask,method=name.split("/")
                if mask=="7" or (spec=="same" and (arm,level,rule)!=(variant,key,method)):
                    continue
            candidate=options[policy]
            rows[case+"/"+name]=tuple(a-b for a,b in zip(candidate,rival,strict=True))
    require(len(rows)==len(names)*(7 if spec=="same" else 73))
    return rows


def run():
    output={}
    checks=0
    for mode,board in read(PATHS).items():
        names=[name for name in board["forward/all"] if "/7/" in name]
        for title,scope in questions():
            for menu in ("same","open"):
                current={}
                for policy in names:
                    rows=constraints(board,scope,policy,menu)
                    current[policy]=solve(rows)
                    checks+=len(rows)
                output[mode+"/"+title+"/"+menu]=current
    require(len(output)==104)
    return dict(costs=["labels","wire","index","scan"],constraints=checks,
                inputs={str(p.relative_to(HERE.parent)):sha256(p.read_bytes()).hexdigest()
                        for p in (*PATHS,HERE/"PLAN.md",HERE/"certify.py",HERE/"price.py",
                                  HERE/"test_certify.py")},groups=output)


if __name__=="__main__":
    require(len(sys.argv)==2)
    t=process_time_ns(),perf_counter_ns()
    results=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(dict(ns=[process_time_ns()-t[0],perf_counter_ns()-t[1]])),file=f)
    print(json.dumps(results,sort_keys=True,separators=(",",":")))
