"""Independent check of the published object and the editor stage."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import *
from commit_lab import launch


def audit(data):
    cases=data["runs"]
    out={}
    mismatches=[]
    for name,rows in (("hia",[r for r in cases if r["arm"]=="hia" and r["fault"]=="clean"]),
                     ("direct",[r for r in cases if r["arm"]=="direct"]),
                     ("faults",[r for r in cases if r["fault"] not in ("clean","path_only")]),
                     ("path_only",[r for r in cases if r["fault"]=="path_only"])):
        out[name]=dict(count=len(rows),correct=sum(r["published"]==GOLD[r["item"]] and r["branch"]==BRANCH[r["item"]] for r in rows),
                       wrong=sum(r["published"] not in (None,GOLD[r["item"]]) for r in rows),
                       withheld=sum(r["published"] is None for r in rows),
                       after_close_empty=sum(not r["closed"] for r in rows),
                       source=sum(r["source_clicks"] for r in rows),
                       editor=sum(sum(k!="undo" for k in r["events"]) for r in rows),
                       undo=sum(r["events"].count("undo") for r in rows),
                       hia_calls=sum(r["calls"] for r in rows))
    for i in range(6):
        pair=[{k:v for k,v in r.items() if k not in ("arm","calls")} for r in cases if r["item"]==i and r["fault"]=="clean"]
        check(len(pair)==2,"pair")
        if pair[0]!=pair[1]:
            mismatches.append(i)
    check(len(cases)==23 and data["source_clicks"]==36+sum(r["source_clicks"] for r in cases),"trial count")
    return dict(**data,summary=out,differences=mismatches)


if __name__=="__main__":
    check(len(sys.argv)==1,"no arguments")
    locked()
    for name,d in json.loads((HERE/"COMMIT_LOCK.json").read_bytes()).items():
        check(digest((HERE/name).read_bytes())==d,"changed companion")
    print(json.dumps(audit(launch("study")),indent=2,sort_keys=True))
