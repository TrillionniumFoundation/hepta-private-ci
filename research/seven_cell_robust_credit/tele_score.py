"""Open references after candidate outputs are fixed. No raw reference or simulator row is published."""
from collections import Counter
import json
from pathlib import Path
import sys

from tele_driver import bind,groups
from tele_fit import HERE,METHODS,RESET,ROUTES,assess,bill,bits,check,digest,dump,pin,read,total
from tele_read import DETAIL,LOOKUP,SIM,USAGE


def compare(new,old,margin):
    gap = [i[3]-j[3] for i,j in zip(new,old,strict=True)]
    exact = sum(i[1]-j[1] for i,j in zip(new,old,strict=True))
    wins = sum(x>0 for x in gap)
    losses = sum(x<0 for x in gap)
    return dict(net=sum(gap),hits=exact,wins=wins,losses=losses,ties=len(gap)-wins-losses,
                passed=sum(gap)>margin*len(gap) and exact>=0 and wins>losses)


def adoption(pair):
    return pair["net"]>0 and pair["hits"]>=0


def score(repo,phase,file):
    run = read(f"tele_run_{phase}.json")
    raw = read(f"tele_input_{phase}.json")
    check(run["phase"]==phase==raw["phase"] and run["code"]==raw["code"]==bind(phase),"phase")
    check(run["input"]==digest(HERE/f"tele_input_{phase}.json") and digest(file)==run["digest"],"predictions")
    values = json.loads(file.read_bytes())
    tasks,_,keys = groups(repo,phase)
    check(pin(dump(keys))==raw["ids"] and len(keys)==len(values)==run["n"]==raw["n"],"same tasks")
    arms = METHODS+("installed",) if phase=="C" else METHODS
    detail = {m:[] for m in arms}
    effects = {m:Counter() for m in arms}
    start,missing,overlap = Counter(),Counter(),Counter()
    unseen = 0
    audit = []
    changes = Counter()
    for k,(x,row) in zip(keys,values,strict=True):
        goal,extra = bits(tasks[k])
        unseen += int(extra>0)
        check(set(row)==set(arms),"arms")
        if phase=="C":
            check(row["installed"]==row[run["installed"]],"reopened actual actions")
        day = []
        for m in arms:
            out,calls,n,absent,error = row[m]
            check(len(calls)<=10 and calls.count(RESET)<=1,"cost")
            check((out is None)==bool(error),"error accounting")
            if m in {"nearest","mode"}:
                check(not calls and not n,"free")
            elif not error:
                check(calls[0]==LOOKUP and calls.count(LOOKUP)==1,"identity first")
                check(set(calls)<={DETAIL,SIM,USAGE,LOOKUP,RESET},"allowed tools")
                if RESET in calls:
                    j = calls.index(RESET)
                    check(SIM in calls[:j] and calls[j+1]==SIM,"readback")
            cost = bill(calls)
            record = assess(out,goal,extra,cost)
            if not error:
                size = out.bit_count()+goal.bit_count()+extra
                diff = (out^goal).bit_count()+extra
                check(record[0]==(10000 if not size else 10000*(size-diff)//size),"F1")
            detail[m].append(record)
            effects[m].update(calls)
            start[m] += n
            missing[m] += int(absent)
            day.append([out,record])
        overlap[x] += 1
        passive,active = row["passive"][0],row["all"][0]
        changes["repaired"] += int(passive!=goal and active==goal and extra==0)
        changes["broken"] += int(passive==goal and active!=goal and extra==0)
        changes["different"] += int(active!=passive)
        changes["disagree"] += int(len({row[m][0] for m in (*ROUTES,"learnt","pooled","all")})>1)
        changes["different_cost"] += int(detail["device"][-1][2]!=detail["line"][-1][2])
        audit.append(day)
    measures = {m:total(records) for m,records in detail.items()}
    check(sum(result["failed"] for result in measures.values())==run["failed"],"failures")
    observe = {k:compare(detail["all"],detail[k],100) for k in ("nearest","mode")}
    benefit = all(q["passed"] for q in observe.values())
    pair = compare(detail["learnt"],detail["line"],0)
    result = dict(phase=phase,code=bind(phase),n=len(values),trace=pin(dump(audit)),
                  prediction=digest(HERE/f"tele_run_{phase}.json"),unseen=unseen,
                  initializations=dict(start),calls={k:dict(x) for k,x in effects.items()},
                  coverage=dict(overlap),table_fallback=missing["table"],effects=dict(changes),
                  scores=measures,versus_free=observe,observation=benefit,learnt_versus_line=pair,
                  active_versus_passive=compare(detail["all"],detail["passive"],0))
    if phase=="B":
        result["decision"] = "learnt" if adoption(pair) else "line"
    elif phase=="C":
        old = read("tele_B.json")
        check(old["code"]==bind("B") and old["phase"]=="B" and
              old["prediction"]==digest(HERE/"tele_run_B.json"),"B identity")
        selected = "learnt" if adoption(old["learnt_versus_line"]) else "line"
        check(selected==old["decision"]==run["installed"],"reopened")
        result["decision"] = selected
        result["added_information"] = benefit and old["observation"]
        comparisons = {m:compare(detail["installed"],detail[m],10) for m in METHODS if m!="learnt"}
        result["compared"] = comparisons
        result["passed"] = all(q["passed"] for q in comparisons.values())
    else:
        check(phase=="dev","phase")
        result["beyond_prior_ceiling"] = measures["all"]["hit"]>=21 and measures["all"]["f1"]>243330
    return result


if __name__=="__main__":
    print(json.dumps(score(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),sort_keys=True,indent=2))
