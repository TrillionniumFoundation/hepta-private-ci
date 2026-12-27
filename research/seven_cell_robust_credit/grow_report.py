"""Frozen endpoints for the 50-site-year test, four transfers and the separate supplement."""
from collections import Counter
from pathlib import Path
import json

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_split_check import digest

LINES = ("H","E","B")
FIXED = ("X","A16","A8","A4","S8","D4")
REFS = ("E0","local_E","B0","A16","M8","M4","boost")
SHOW = (*FIXED,"E_X","E_A16","same_X","same_A16","old","M8","M4","boost","H0","parent","local_E","E0","B0")
TESTS = (("A16","X"),("same_A16","old"),("same_A16","same_X"),("A16","E_X"),("A16","E_A16"))


def sums(rows,key):
    return [sum(x["scores"][key][i] for x in rows.values()) for i in range(3)]


def pair(rows,a,b):
    p,q = sums(rows,a),sums(rows,b)
    check(all(x["scores"][a][2]==x["scores"][b][2] for x in rows.values()))
    save = {k:x["scores"][b][1]-x["scores"][a][1] for k,x in rows.items()}
    def groups(which):
        g = Counter()
        for k,v in save.items():
            g[which(k)] += v
        return dict(sorted(g.items()))
    return dict(save=q[1]-p[1],hits=p[0]-q[0],same_plan=sum(
        x["scores"][a][3]==x["scores"][b][3] for x in rows.values()),
        win=sum(x>0 for x in save.values()),loss=sum(x<0 for x in save.values()),
        tied=sum(x==0 for x in save.values()),site=groups(lambda k:k[:-5]),
        year=groups(lambda k:k[-4:]),block=groups(lambda k:(int(k[-4:])-2016)//2),
        worst=min(save.items(),key=lambda t:(t[1],t[0])))


def endpoint(rows,a,b):
    p = pair(rows,a,b)
    ok = (len(rows)>=40 and p["win"]>=35 and sum(v>0 for v in p["site"].values())>=4
          and len(p["block"])==5 and min(p["block"].values())>0 and p["hits"]>=0)
    return dict(**p,passed=ok)


def stage(i,prior):
    frozen,grade,review = [recorded(f"grow_{k}{i}.json") for k in ("stage","release","review")]
    book = recorded(f"hour_search{i}.json")["sites"]
    check(grade["index"]==i==frozen["index"]==review["index"])
    check(review["result"]==digest(wire(grade)) and grade["stage"]==digest(wire(frozen)))
    check(grade["actions"]==review["actions"] and frozen["previous"]==prior)
    rows = grade["records"]
    check(set(rows)|set(grade["missing"])==set(book) and set(rows).isdisjoint(grade["missing"]))
    hours = sum(v["hours"] for v in rows.values())
    check(hours==review["verified"]["hours"] and len(rows)==review["verified"]["stations"])
    for k,x in rows.items():
        check(len({v[2] for j,v in x["scores"].items() if not j.startswith(("same_","old"))})==1)
        check(all(x["scores"]["same_"+j][2]==x["scores"]["old"][2] for j in ("X","A16")))
        for label in ("X","A16"):
            check(x["scores"]["E_"+label]==x["scores"][book[k]["search"][label]["best"]])
    size = 6 if i<5 else 1
    fits = size*len(frozen["prior"])
    work = size*hours
    extracts = size*sums(rows,"H0")[2]
    calls = {k:v["calls"] for k,v in grade["selection"].items()}
    check(sum(calls.values())==review["verified"].get("calls",0))
    # Each regular route makes two correct calls per hour including each control and M8,M4.
    check(grade["native"][1]["correct"]==2*hours*(size*3+4))
    panel = sum(sum(book[k]["hours"]) for k in frozen["prior"])
    cost = dict(hours=hours,rows=len(rows),train=panel,fit_per_line=fits,
                fit_rows_per_line=size*panel,rank_per_line=work,reads_per_line=extracts,
                native_correct_per_line=2*work,calls=calls,actions=grade["actions"],
                sums={k:sums(rows,k) for k in SHOW},checked=review["verified"])
    if i<5:
        cost.update(choice={k:[v["E"],v["H"]] for k,v in grade["selection"].items()})
    return frozen,grade,review["result"],cost


def elapsed(key,stages,parts):
    times = recorded(f"grow_measured_{key}.json")
    check(set(times)==set(map(str,range(6))))
    totals = {}
    for i in parts:
        t = times[str(i)]
        check(t["actions"]==stages[i]["actions"] and len(t["run"])==stages[i]["rows"])
        def add(name,v):
            check(len(v)==2 and all(type(x)==int and x>=0 for x in v))
            a,b = totals.get(name,(0,0))
            totals[name] = [a+v[0],b+v[1]]
        for kind in ("stage","second"):
            check(set(t[kind])==set(LINES+("inputs","boost")))
            for k,p in t[kind].items():
                add(kind+"_"+k,p)
        for r in t["run"].values():
            check(set(r)==set(LINES+("ordinary","boost")))
            for k,p in r.items():
                add("action_"+k,p)
        check(sorted(t["selection"])==(sorted(LINES) if i<5 else []))
        for name,phase in t["selection"].items():
            for k,p in phase.items():
                add(k+"_"+name,p)
    return totals


def report():
    previous = None
    main,follow,missing,steps,work = {},{},{},[],[]
    carry = {k:[] for k in LINES+("parent","local_E")}
    for i in range(6):
        lock,result,previous,cost = stage(i,previous)
        check(lock["programs"]==carry)
        rows = result["records"]
        check(len(rows)+len(result["missing"])==(10 if i<5 else 3))
        work.append(cost)
        if i<5:
            by = result["selection"]
            def get(k,j):
                return lock["paths"][k]["candidates"][j]["program"]
            check(all(get(k,0)==carry[k] for k in LINES))
            cost["search"] = {k:lock["paths"][k]["search"]["trials"] for k in LINES}
            new = dict(H=get("H",by["H"]["H"]),local_E=get("H",by["H"]["E"]),parent=get("H",0),
                       E=get("E",by["E"]["E"]),B=get("B",1))
            check(not main.keys()&rows.keys())
            main.update(rows)
            missing.update(result["missing"])
            if i:
                follow.update(rows)
                delta = pair(rows,"H0","parent")
                changes = sum(r["changes"]["parent"] for r in rows.values())
                changed = carry["H"]!=carry["parent"]
                if not changed:
                    check(not changes and delta["same_plan"]==len(rows))
                # A changed program with action gains would also need a new-B routing witness.
                eligible = (changed and changes>0 and delta["save"]>0 and delta["hits"]>=0
                            and 2*delta["win"]>=len(rows))
                check(not eligible)
                steps.append(dict(index=i,program_changed=changed,action_xor=changes,
                                  saved=delta["save"],hit=delta["hits"],win=delta["win"],passed=eligible))
            carry = new
        else:
            supplement = dict(missing=result["missing"],programs=carry,
                              baseline=pair(rows,"A16","X"),versus={r:pair(rows,"H0",r) for r in REFS})
    check(len(main)+len(missing)==50 and len(steps)==4)
    comparison = {k:pair(follow,"H0",k) for k in REFS}
    check(all(x["scores"]["H0"]==x["scores"]["A16"] for x in main.values()))
    gains = all(v["save"]>0 and v["hits"]>=0 for v in comparison.values())
    gains = gains and min(comparison["E0"]["block"].values())>=0
    chain = any(x["passed"] and y["passed"] for x,y in zip(steps,steps[1:]))
    grouped = {}
    for label,parts in (("main",range(5)),("future",range(1,5)),("supplement",[5])):
        counts = {k:sum(work[i][k] for i in parts) for k in
                  ("hours","rows","train","fit_per_line","fit_rows_per_line",
                   "rank_per_line","reads_per_line","native_correct_per_line")}
        counts["calls"] = {k:sum(work[i]["calls"].get(k,0) for i in parts) for k in LINES}
        counts["proposal_scores"] = {k:sum(work[i].get("search",{}).get(k,0) for i in parts) for k in LINES}
        grouped[label] = dict(counts=counts,ns={k:elapsed(k,work,parts) for k in ("rog","pocket")})
    return dict(main={k:sums(main,k) for k in SHOW},missing=missing,
                zeros=sorted(k for k,x in main.items() if x["scores"]["old"][2]==0),
                endpoints={a+"_"+b:endpoint(main,a,b) for a,b in TESTS},
                posthoc={k:pair(main,k,"A16") for k in ("M8","M4","boost","E0","B0")},
                totals=grouped,blocks=work,steps=steps,
                following={k:sums(follow,k) for k in SHOW},comparison=comparison,
                passes=dict(comparisons=gains,chain=chain,combined=gains and chain),supplement=supplement)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
