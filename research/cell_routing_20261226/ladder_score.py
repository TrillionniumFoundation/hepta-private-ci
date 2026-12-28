"""Read committed actions, reveal three historical panels, and audit headroom."""
from pathlib import Path
from itertools import product
import json
import sys

from dispatch_risk import INPUT
from massive_data import checked
from massive_panel import body, digest, require
from risk_input import inputs

PIN = "a5bc93dccaa23df0675cbf6d071a6a7666ba3b52aa989fa139280234cbf272fc"


def counts(rows, truth, head, extra):
    result = [0]*4
    gains = [0]*4
    chosen = set(rows["take"][:extra])
    for k,(old,answers,y) in enumerate(zip(rows["old"],rows["answers"],truth,strict=True)):
        if old or k in chosen:
            good = y in answers if head == 4 else y == answers[head]
            col = 0 if good else {-1:3,-2:2}.get(y,1)
            result[col] += 1
            if not old:
                gains[col] += 1
    return result, gains


def limits(rows, truth):
    a,b = [counts(rows,truth,h,0)[0] for h in (0,1)]
    return [max(a[0],b[0])+1]+[min(x,y) for x,y in zip(a[1:],b[1:],strict=True)]


def passes(obs, target):
    return obs[0] >= target[0] and all(obs[j] <= target[j] for j in range(1,4))


def inventory(groups, original, level):
    for g,ref in zip(groups,original,strict=True):
        require(g["ids"] == [r.index for r in ref] and g["old"] == [r.old for r in ref], "mask")
        require(len(g["take"])==len(set(g["take"]))==min(3,g["eligible"]) and
                all(0<=k<len(ref) and not ref[k].old for k in g["take"]), "appends")
        for a,r in zip(g["answers"],ref,strict=True):
            require(len(a)==4 and all(type(i)==int and 0<=i<15 for i in a) and
                    max(a[:3],key=a[:3].count)==a[-1], "majority")
            if level == 12:
                require(a[:2]==[r.a,r.b], "original predictions")


def total(v):
    return list(map(sum,zip(*v,strict=True)))


def evaluate(base, current, truth, head, extra):
    rows = [counts(x,y,head,extra) for x,y in zip(current,truth,strict=True)]
    obs, delta = zip(*rows,strict=True)
    tests = [[passes(o,limits(g,y)) for o,g,y in zip(obs,ref,truth,strict=True)]
             for ref in (base,current)]
    return dict(total=total(obs),gains=total(delta),domains=obs,additions=delta,
                joint=list(map(sum,tests)),passed=tests)


def run(location,*args):
    folder = Path(location)
    plan = checked(folder / "ladder_actions.json",PIN)
    tables = {}
    for level in plan["levels"]:
        q = json.loads((folder / (str(level)+".json")).read_bytes())
        require(digest(q) == plan["masks"][str(level)],"prediction commitment")
        tables[level] = q
    panels = {}
    for panel,original,truth,_ in inputs(*args):
        require(digest(original) == INPUT[panel], "old data")
        result = {}
        for n,table in tables.items():
            current = table[panel]
            inventory(current,original,n)
            result[str(n)] = {str(h)+"_"+str(c):evaluate(tables[12][panel],current,truth,h,c)
                              for h,c in product(range(5),(0,1,3))}
        panels[panel] = result
    require(sorted(panels)==sorted(plan["panels"]), "panels")
    return dict(predictions=PIN, oracle=4, panels=panels)


if __name__ == "__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
