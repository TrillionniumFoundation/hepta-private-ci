"""Scoring process. The planner and transport never import this module."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import HERE,launch,check

# Calculated separately from the eight published facts, used only after worker exit.
GOLD=("167","-25","143","8","36","132")
BRANCH=(None,None,None,None,[23,True],[12,False])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def locked():
    lock=json.loads((HERE/"LOCK.json").read_bytes())
    for f,identity in lock["files"].items():
        check(digest((HERE/f).read_bytes())==identity,"changed file "+f)
    for f,identity in lock["software"].items():
        check(digest(Path(f).read_bytes())==identity,"different application")


def score(x):
    rows=[]
    for r in x["runs"]:
        i=r["item"]
        check(not r["before"],"unexpected data")
        check(r["trace"][0]==r["trace"][-1]==["AC",0],"source clear")
        check(r["source_clicks"]==2*len(r["trace"]),"observation cost")
        rows.append(dict(**r,correct_source=str(r["value"])==GOLD[i] and r["branch"]==BRANCH[i],
                         disk_correct=r["written"]==GOLD[i],wrong_saved=bool(r["written"]) and r["written"]!=GOLD[i],
                         false_confirmation=r["confirmed"] and r["written"]!=GOLD[i],
                         initial_clear=not r["restored"],closed_clear=not r["disk_after_close"]))
    def summary(part):
        return dict(cases=len(part),**{k:sum(int(r[k]) for r in part) for k in
                ("correct_source","attempted","confirmed","disk_correct","wrong_saved","false_confirmation",
                 "initial_clear","closed_clear","source_clicks","calls")},
                editor_clicks=sum(sum(x!="undo" for x in r["events"]) for r in part),
                editor_undo_commands=sum(r["events"].count("undo") for r in part))
    paired=[]
    data={}
    groups={a:[r for r in rows if r["arm"]==a and r["fault"]=="clean"] for a in ("hia","direct")}
    for a in groups:
        check(len(groups[a])==len(GOLD),"paired size")
        data[a]=summary(groups[a])
    for i,(h,d) in enumerate(zip(groups["hia"],groups["direct"])):
        if any(h[k]!=d[k] for k in h if k not in ("arm","calls")):
            paired.append(i)
    data["interventions"]=summary([r for r in rows if r["fault"]!="clean"])
    check(x["source_clicks"]==36+sum(r["source_clicks"] for r in rows),"all clicks")
    return dict(code=x["code"],source_calibration=36,source_clicks=x["source_clicks"],readings=x["reads"],
                summary=data,different_pair=paired,records=rows)


if __name__=="__main__":
    locked()
    check(sys.argv[1:] in ([],["smoke"]),"no extra options")
    if sys.argv[1:]:
        data=launch("smoke")
        check(data==json.loads((HERE/"SMOKE.json").read_bytes()),"smoke differs")
    else:
        data=score(launch("study"))
    print(json.dumps(data,sort_keys=True,indent=2))
