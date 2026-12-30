"""Only the outer process sees the expected task outcomes."""
import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import HERE,launch,check,BINARY
from goals import GOALS,ARMS

EXPECTED=(4,3,21,14,18,9)
EXPECTED_BRANCH=(None,[5,False],[7,True],[7,True],[16,False],[6,True])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(x):
    return sha(json.dumps(x,sort_keys=True,separators=(",",":")).encode())


def validate():
    files=json.loads((HERE/"LOCK.json").read_bytes())
    for path,identity in files.items():
        check(sha((HERE/path).read_bytes())==identity,"changed source "+path)
    data=json.loads((HERE.parent/"action_live"/"SMOKE.json").read_bytes())
    for path in (BINARY,"/etc/X11/app-defaults/XCalc","/usr/share/man/man1/xcalc.1.gz"):
        p=Path(path)
        check(sha(p.read_bytes())==data["sha256"][p.name],"software mismatch")


def detail(arm):
    return {k:([{p:u for p,u in row.items() if p!="calls"} for row in v] if k=="trials" else v)
            for k,v in arm.items() if k!="calls"}


def summarize(arm):
    check(len(arm["trials"])==len(GOALS)==len(EXPECTED),"completion")
    statuses=[]
    press=[]
    failed=[]
    values=[]
    correct_branch=0
    divergent=[]
    for i,t in enumerate(arm["trials"]):
        obs=t["observations"]
        check(obs[0]==obs[-1]==["AC",0] and len(obs)<=44,"bounded, reset")
        v=t["value"]
        if t["outcome"]=="result":
            check(obs[-2]==["=",v],"current display")
            status="correct" if v==EXPECTED[i] else "wrong"
        else:
            status=t["outcome"]
            check(v is None and status in ("refused","aborted"),"unverified result")
        statuses.append(status)
        values.append(v)
        if i:
            if t["branches"] and t["branches"][-1]==EXPECTED_BRANCH[i]:
                correct_branch+=1
            if any(x!=EXPECTED_BRANCH[i] for x in t["branches"]):
                divergent.append(i)
        press.append(2*len(obs))
        if t["reasons"]:
            failed.append([i,t["reasons"]])
    reads=arm["reads"]
    check(sum(press)==2*reads,"task cost")
    return dict(correct=statuses.count("correct"),wrong=statuses.count("wrong"),
                refused=statuses.count("refused"),aborted=statuses.count("aborted"),
                values=values,status=statuses,branch_last_correct=correct_branch,
                divergent_observations=divergent,issues=failed,presses_each=press,presses=sum(press),
                audit_extra=2*(arm["total"]-reads),rollback=arm["rollback"],
                probes=arm["probes"],edits=arm["edits"],calls=arm["calls"],sha256=digest(detail(arm)))


def score(raw):
    summary={}
    total={a:{k:0 for k in ("correct","wrong","refused","aborted","presses","calls","audit_extra","branch_last_correct")}
           for a in ARMS}
    diffs=[]
    for profile,row in raw.items():
        arms=row["arms"]
        if detail(arms["direct"])!=detail(arms["hia"]):
            diffs.append(profile)
        results={a:summarize(v) for a,v in arms.items()}
        for a,d in total.items():
            for k in d:
                d[k]+=results[a][k]
        summary[profile]=dict(presses=row["presses"],calibration=row["calibration"],arms=results)
    evidence={}
    for profile,arm,i in [("swap","weak",1),("swap","retry",1),("swap","hia",1),
                           ("swap","hia",2),("silent","hia",0),("collision","hia",1)]:
        evidence[profile+"-"+arm+"-"+str(i)]=raw[profile]["arms"][arm]["trials"][i]
    check(len({r["code"] for r in raw.values()})==1,"LCD code changed")
    return dict(results=summary,totals=total,direct_hia_differences=diffs,
                lcd_code=raw["normal"]["code"],traces=evidence,raw_sha256=digest(raw),
                all_clicks=sum(row["presses"] for row in raw.values()))


if __name__=="__main__":
    check(len(sys.argv)==1,"no options")
    validate()
    print(json.dumps(score(launch("study")),sort_keys=True,indent=2))
