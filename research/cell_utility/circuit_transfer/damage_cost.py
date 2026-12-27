"""Break-even costs in fixed action tables. No outcome outside the observed panels is inferred."""
from fractions import Fraction as Q
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_bytes())


def require(x):
    if not x:
        raise ValueError("inconsistent score table")


def regions(options,min_cost=Q(1)):
    answer = {}
    for name,(a,b) in options.items():
        low,high = min_cost,None
        for x,y in options.values():
            # (b-y)*cost <= a-x.
            if b==y:
                if x>a:
                    high = Q(-1)
                    break
                continue
            cross = Q(a-x,b-y)
            if b>y:
                high = cross if high is None else min(cross,high)
            else:
                low = max(low,cross)
        if high is None or high>=low:
            answer[name] = [str(low),str(high) if high is not None else None]
    return answer


def result():
    gate = read("support_gate.json")
    data = read("protected.json")["scores"]
    data["f"] = read("protected_fourth.json")["all"]["rows"]
    tables = {}
    for key,panel in data.items():
        parent = panel["parent"]["fresh"]
        t = {"parent":[0,0]}
        for k in ("solve","linear","unprotected","B16","L16"):
            p = panel[k]
            a,b = p["switches"] if key!="f" else (p["rescued"],p["broken"])
            require(parent+a-b==p["fresh"])
            t[k] = [a,b]
            new,_,m,n,_ = gate["by_panel"][key][k]
            require(parent+m-n==new)
            t[k+"_gate"] = [m,n]
        tables[key] = t
    totals = {k:[sum(t[k][j] for t in tables.values()) for j in (0,1)] for k in t}
    tables["all"] = totals
    out = {}
    for k,t in tables.items():
        clean = {j:t[j] for j in ("parent","solve","solve_gate")}
        out[k] = dict(values=t,all=regions(t),no_anchor_change=regions(clean))
    require(out["all"]["all"]=={"solve":["1","47/31"],"solve_gate":["47/31","69/22"],
                                "parent":["69/22",None]})
    return dict(panels=out,scope="fresh languages, gross utility, observed policies only",settlement=False)


if __name__=="__main__":
    print(json.dumps(result(),sort_keys=True,separators=(",",":")))
