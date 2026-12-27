"""Move current outcomes to a separate file, and only score after all action IDs exist."""
from collections import Counter
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import amount,recorded
from grow_search import decide
from grow_stage import PATHS
from hour_source import load,panel,sample,tag
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def send(path,value):
    with path.open("xb") as out:
        out.write(wire(value))


def split(index,source,target):
    refs = recorded(f"hour_c{index}_source.json")
    stage = recorded(f"grow_stage{index}.json")
    wanted = {tag(city,y,"C") for city,y in panel(index)}
    check(set(refs)==wanted and {p.name for p in source.iterdir()}=={n+".csv" for n in wanted})
    visible,truth,missing = {},{},dict(stage["missing"])
    for site,year in panel(index):
        key = tag(site,year,"")
        g,meta = load(source,site,year,"C")
        check(meta==refs[key+"C"])
        if sample(g,"C") is None:
            missing.setdefault(key,[]).append("C")
        if key in missing:
            continue
        all_rows = sorted(t for group in g for t in group)
        visible[key] = [[s,x] for s,x,y in all_rows]
        truth[key] = [amount(t) for t in all_rows]
    roster = dict(index=index,requests=visible)
    hidden = dict(index=index,answer=truth,missing=missing,roster=digest(wire(roster)))
    target.mkdir(mode=0o700)
    send(target/"visible.json",roster)
    send(target/"outcomes.json",hidden)
    return dict(index=index,visible=digest(wire(roster)),hidden=digest(wire(hidden)),stations=len(truth))


def assess(positions,losses,calendar,caps):
    chosen = set(positions)
    check(positions==sorted(chosen) and chosen<=set(range(len(losses))))
    ordered = sorted(set(calendar))
    usage = Counter(calendar[j] for j in positions)
    if caps is not None:
        check([usage[d] for d in ordered]==caps)
    h = sum((i in chosen)==(v>20) for i,v in enumerate(losses))
    l = sum(20 if i in chosen else v for i,v in enumerate(losses))
    return [h,l,len(positions),digest(wire(positions))]


def grade(index,work,gepa):
    stage = recorded(f"grow_stage{index}.json")
    visible,hidden,action = [json.loads((work/(f+".json")).read_bytes()) for f in
                             ("visible","outcomes","actions")]
    check(hidden["roster"]==action["requests"]==digest(wire(visible)))
    check(visible["index"]==hidden["index"]==index and action["stage"]==digest(wire(stage)))
    check(set(action["orders"])==set(hidden["answer"])==set(visible["requests"]))
    records = {}
    for key,values in sorted(action["orders"].items()):
        calendar = [s[:10] for s,x in visible["requests"][key]]
        err = hidden["answer"][key]
        check(len(err)==len(calendar))
        count = Counter(calendar)
        fourth = [count[k]//4 for k in sorted(count)]
        check(fourth==values["caps"]["quarter"])
        seq = values["plans"]
        same = values["caps"]["same"]
        check(len(seq["old"])==sum(same))
        scores = {}
        for name,pos in seq.items():
            rule = None if name=="old" else (same if name.startswith("same_") else fourth)
            scores[name] = assess(pos,err,calendar,rule)
        for label,pick in stage["prior"][key]["choice"].items():
            scores["E_"+label] = scores[pick]
        def difference(a,b):
            return len(set(seq[a])^set(seq[b]))
        changed = {k:difference("H0",k) for k in ("E0","B0","parent","local_E","A16","M8","boost")}
        records[key] = dict(hours=len(err),scores=scores,changes=changed,teacher=values["boost"],
                            caps=digest(wire(values["caps"])))
    chosen,timing = {},{}
    if index<5:
        first = sorted(k for k in records if k.endswith(str(2016+2*index)))
        second = sorted(set(records)-set(first))
        check(first and second)
        lib = engine(gepa)
        for line in PATHS:
            table = {k:[v["scores"][f"{line}{i}"][:3] for i in range(6)] for k,v in records.items()}
            chosen[line],timing[line] = decide(lib,table,first,second,2016+index*2)
    return dict(index=index,stage=action["stage"],roster=hidden["roster"],answers=digest(wire(hidden)),
                actions=digest(wire(action)),native=action["native"],missing=hidden["missing"],
                records=records,selection=chosen),timing


if __name__=="__main__":
    mode,n,a,b,*args = sys.argv[1:]
    if mode=="split":
        print(json.dumps(split(int(n),Path(a),Path(b)),sort_keys=True))
    else:
        check(mode=="grade")
        outcome,elapsed = grade(int(n),Path(a),Path(b))
        send(Path(args[0]),elapsed)
        sys.stdout.buffer.write(wire(outcome))
