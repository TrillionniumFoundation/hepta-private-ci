"""Only the scorer and its independent replay open the held-out charges."""
from collections import Counter
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_reference import recorded
from metro_fit import inputs,write
from metro_source import SITES,YEARS
from scale_audit import check
from settle_split_check import digest


def split(source,folder):
    stage,ref = recorded("metro_fitted.json"),recorded("metro_c.json")
    check({p.name for p in source.iterdir()}=={k+".csv" for k in ref} and len(ref)==50)
    requests,values,plain,missing = {},{},{},dict(stage["missing"])
    for y in YEARS:
        for s in SITES:
            k = f"{s}_{y}"
            sample,roster,amount,raw = inputs(source,ref,k,"C")
            if not sample:
                missing.setdefault(k,[]).append("C")
            if k not in missing:
                requests[k] = roster
                values[k] = amount
                origin = set(raw)
                plain[k] = [i for i,(t,_) in enumerate(roster) if t in origin]
    public = dict(requests=requests)
    hidden = dict(roster=digest(wire(public)),answer=values,raw=plain,missing=missing)
    folder.mkdir(mode=0o700)
    write(folder/"shown",public)
    write(folder/"sealed",hidden)
    print(len(requests),sum(map(len,values.values())),hidden["roster"],digest(wire(hidden)))


def grade(folder):
    public,hidden,action = [json.loads((folder/k).read_bytes()) for k in ("shown","sealed","actions")]
    check(action["roster"]==hidden["roster"]==digest(wire(public)))
    check(action["stage"]==digest(wire(recorded("metro_fitted.json"))))
    check(hidden["answer"].keys()==public["requests"].keys()==action["positions"].keys())
    results = {}
    for k,choices in sorted(action["positions"].items()):
        loss = hidden["answer"][k]
        raw = set(hidden["raw"][k])
        calendar = [t[:10] for t,x in public["requests"][k]]
        check(len(loss)==len(calendar) and max(raw,default=-1)<len(loss))
        n = len(loss)
        limits = Counter({d:v//4 for d,v in Counter(calendar).items()})
        scores = {}
        for label,items in sorted(choices.items()):
            check(items==sorted(set(items)) and set(items)<=set(range(n)))
            if label.startswith("q_"):
                check(Counter(calendar[i] for i in items)==limits)
            mask = set(items)
            def count(ids):
                return [sum((i in mask)==(loss[i]>20) for i in ids),
                        sum(20 if i in mask else loss[i] for i in ids),
                        sum(i in mask for i in ids)]
            scores[label] = count(range(n))+count(raw)
        results[k] = dict(tasks=n,raw=len(raw),scores=scores,
                          positions=digest(wire(choices)))
    volume = {}
    for name in next(iter(results.values()))["scores"]:
        volume[name] = Counter(public["requests"][s][j][0][:10]
            for s,table in action["positions"].items() for j in table[name])
    check(all(v==volume["q_X" if k.startswith("q_") else "old"] for k,v in volume.items()))
    check(sum(volume["old"].values())==action["allocated"])
    return dict(roster=hidden["roster"],answers=digest(wire(hidden)),actions=digest(wire(action)),
                model=action["stage"],native=action["native"],records=results,days=action["days"],
                missing=hidden["missing"],calendar=digest(wire(volume)))


if __name__=="__main__":
    command,*args = sys.argv[1:]
    if command=="split":
        split(*map(Path,args))
    else:
        check(command=="grade" and len(args)==1)
        sys.stdout.buffer.write(wire(grade(Path(args[0]))))
