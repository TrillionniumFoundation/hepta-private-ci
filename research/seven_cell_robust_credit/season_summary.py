"""Apply the declared four out-of-window conditions, including previous-selector controls."""
from pathlib import Path
import json

from deferred_check import wire
from season_market import ALL,POLICY,CHALLENGERS,check,meta,digest
from season_run import file


def selection(row):
    ids = {name:i for i,name in enumerate(ALL)}
    ids.update(row["choice"]["choices"])
    ids.update(active=ids[row["active"]],parent=ids[row["parent"]])
    return ids


def compare(rows,model,other):
    hits = loss = changes = wins = n = 0
    for item in rows:
        names = selection(item)
        i,j = names[model],names[other]
        for key,data in item["table"].items():
            first,ref = data[i],data[j]
            check(first[2]==ref[2] and len(data)==len(ALL))
            hits += first[0]-ref[0]
            loss += ref[1]-first[1]
            wins += int(first[1]<ref[1])
            changes += int(item["action_hash"][key][i]!=item["action_hash"][key][j])
            n += 1
    return dict(savings=loss,hits=hits,changed=changes,strict=wins,total=n,
                passed=loss>0 and hits>=0 and 2*wins>=n and changes>0)


def assessment(rows):
    fixed = ("M8","cache","west","left","right","tie_left","both","boost","gepa")
    all_checks = {"switch":fixed,"guard":("gepa",),"active":fixed+("switch","guard","minimum","recent","parent")}
    m = {method:{c:compare(rows,method,c) for c in controls} for method,controls in all_checks.items()}
    edits = []
    periods = []
    for j,row in enumerate(rows):
        check(row["index"]==j and row["previous"]==[digest(wire(p)) for p in rows[:j]])
        parent,selected,review = meta(rows[:j])
        check((parent,selected,review)==(row["parent"],row["active"],row["review"]))
        names = selection(row)
        check(all(names[k] in row["choice"]["log"]["accepted"] for k in POLICY))
        local = {name:compare([row],name,"M8") for name in (*ALL,*POLICY,"active")}
        effect = compare([row],"active","parent")
        edits.append(parent!=selected and effect["passed"])
        periods.append(dict(index=j,parent=parent,active=selected,choice=names["active"],
                            frozen=names[parent],effect=effect,models=local))
    passed = {label:all(r["passed"] for r in terms.values()) for label,terms in m.items()}
    chain = any(a and b for a,b in zip(edits,edits[1:]))
    return dict(segments=len(rows),comparisons=m,passes=passed,edits=edits,periods=periods,
                successive=chain,finite_update=passed["active"] and chain,
                calls=sum(r["choice"]["log"]["calls"] for r in rows),
                reads=sum(r["reads"] for r in rows),hours=sum(r["samples"] for r in rows))


def final():
    rows = []
    meta_rows = file("season_sources")
    counts = {k:0 for k,_,_ in meta_rows}
    for j in range(5):
        row = file(f"season_score_{j}")
        source = file(f"season_panel_{j}")
        action = file(f"season_actions_{j}")
        plan = file(f"season_plan_{j}")
        check(row["inputs"]==digest(wire(source)) and row["action_receipt"]==digest(wire(action)))
        check(source["plan"]==action["plan"]==digest((Path(__file__).resolve().parent/f"season_plan_{j}.json").read_bytes()))
        check(all(row[k]==v for k,v in plan.items()))
        check(set(source["sources"])==set(counts) and set(row["table"])==set(action["keys"]))
        for name,v in source["sources"].items():
            counts[name] += v["rows"]
        rows.append(row)
    expected = {k:int(v["n"]) for k,v,_ in meta_rows}
    return dict(**assessment(rows),raw=counts,expected=expected,counts_match=counts==expected)


if __name__=="__main__":
    print(json.dumps(final(),sort_keys=True,indent=2))
