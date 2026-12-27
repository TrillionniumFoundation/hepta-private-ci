"""Regenerate each selection before its new segment. The action path opens no new answers."""
import json
from pathlib import Path
import sys
from threadpoolctl import threadpool_limits

from season_feed import write
from season_market import (ALL,HERE,Kernel,Switch,actions,check,develop,digest,elapsed,engine,
                           phase,watch,wire)


def file(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def plan(old,lib,i):
    prior = [file(f"season_score_{j}") for j in range(i)]
    selected,cost = phase(i,lib,old,prior)
    selected = json.loads(wire(selected))
    if i==0:
        check(selected==file("season_initial")["initial"])
    return selected,cost


def run(op,root,hour,native,gepa,index,work):
    i = int(index)
    check(op in ("plan","apply") and i in range(5))
    cost = {}
    t = watch()
    lib = engine(gepa)
    f = Switch(native)
    api = Kernel(hour)
    try:
        old,model,stamp = develop(root,api,f)
        check(file("season_initial")["development"]==stamp)
        cost["preparation"] = elapsed(t)
        selected,clock = plan(old,lib,i)
        cost.update(clock)
        if op=="plan":
            return selected
        home = work/str(i)
        check(selected==file(f"season_plan_{i}")==json.loads((home/"plan").read_bytes()))
        source = file(f"season_panel_{i}")
        check(source["index"]==i and source["plan"]==digest((home/"plan").read_bytes()))
        raw = (home/"visible").read_bytes()
        check(digest(raw)==source["visible"])
        visible = json.loads(raw)
        masks = {}
        t = watch()
        for k,v in visible.items():
            cand = actions(v,api,f,model) if v else None
            if cand is not None:
                masks[k] = cand
        cost["actions"] = elapsed(t)
        check(len(masks)>=5)
        write(home/"choices",wire(masks))
        # Timing varies across hosts. Retain first completed readings, not a minimum.
        if not (home/"clock").exists():
            write(home/"clock",wire(cost))
        return dict(index=i,plan=source["plan"],visible=source["visible"],models=ALL,
                    actions=digest(wire(masks)),keys=sorted(masks),calls=dict(api.calls))
    finally:
        api.close()
        f.close()


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(sys.argv[1],*map(Path,sys.argv[2:6]),sys.argv[6],Path(sys.argv[7])),
                         sort_keys=True,indent=2))
