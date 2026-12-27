"""Independently combine the locked forecasts on the next period."""
from itertools import chain
from pathlib import Path
import sys

from spring_review import FIXED, NAMES, S, calendar, check, error, fingerprint
from spring_review import inspect, read, table, wire


def analyze(history,source,recent):
    old,files,future=[read(s) for s in ("delay_c.json","spring_pre.json","spring_test.json")]
    design=read("spring_lock.json")
    saved=read("spring_score.json")
    check(saved["lock"]==fingerprint(design) and saved["unit"]==256*S*S)
    check(saved["input"]==fingerprint(future))
    cases={}
    target_size=0
    for s in FIXED:
        train=design["sites"][s]
        test=saved["sites"][s]
        na=s+"-2025C"
        nb=s+"-202601.csv"
        nc=s+"-202605.csv"
        a=inspect(history/(na+".csv"),2025,"C",old[na],train["a"])
        b=inspect(source/nb,2026,"A",files[nb],train["b"])
        c=inspect(recent/nc,2026,"B",future[nc],test["c"])
        check(test["eligible"]==(train["eligible"] and test["c"]["complete"]))
        if not test["eligible"]:
            continue
        p,labels=calendar(table(a+b),c)
        flat={k:list(chain.from_iterable(v)) for k,v in p.items()}
        y=list(chain.from_iterable(labels))
        target_size+=len(y)
        report={}
        def risk(title,left,right,u):
            vector=[16*x+u*(z-x) for x,z in zip(flat[left],flat[right],strict=True)]
            total=16*(16-u)*error(flat[left],y)+16*u*error(flat[right],y)-u*(16-u)*error(flat[left],flat[right])
            check(test["scores"][title]==dict(loss=total,hash=fingerprint(vector)))
            report[title]=total
        for name in NAMES:
            risk(name,name,name,0)
        for name,rec in train["starts"].items():
            base=rec["trace"]["external"]
            alt=min(rec["trace"]["accepted"],key=lambda k:sum(rec["trace"]["panel"][k]))
            risk("E_"+name,base,base,0)
            risk("R_"+name,alt,alt,0)
            risk("J_"+name,base,*rec["J"])
            risk("H_"+name,base,*rec["H"]["pair"])
        check(set(report)==set(test["scores"]))
        cases[s]=report
    summary=dict(labels=target_size,order=list(FIXED),unit=256*S*S,available=len(cases)==len(FIXED),
                 verified=fingerprint(saved))
    if summary["available"]:
        summary["total"]={k:sum(row[k] for row in cases.values()) for k in next(iter(cases.values()))}
        def margins(candidate,reference):
            xs=[cases[s][reference]-cases[s][candidate] for s in FIXED]
            return dict(gain=xs,total=sum(xs),drop=[sum(xs)-g for g in xs])
        main=margins(NAMES[0],NAMES[1])
        summary["memory"]=main
        summary["replicated"]=min(main["gain"])>0
        searches={start:{other:margins("H_"+start,other) for other in
                   ["E_"+start,"J_"+start,"R_"+start,NAMES[0]]} for start in NAMES[:2]}
        summary["searches"]=searches
        summary["dominates"]=all(min([row["total"]]+row["drop"])>0
                                 for coll in searches.values() for row in coll.values())
    return summary


if __name__=="__main__":
    sys.stdout.buffer.write(wire(analyze(*map(Path,sys.argv[1:]))))
