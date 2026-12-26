"""Join actual prices to the locked polling traces, never feed them into routing."""
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check,serialize
from ..direct_lag_range.metrics import value
from ..direct_lag_range.sweep import HOUR
from ..direct_five_slots.measure import prices
from ..direct_poll_curve.sweep import MODES
from .price import panel


FIELDS = ("solved","switches","net","agent_cost","user_cost")


def calculate(tasks,dates,pieces,leader):
    seen = {}
    rows = []
    for upper,path,frames,prices_at_delay in pieces:
        if path not in seen:
            v = value(tasks,dates,path,leader)
            v.update(prices(tasks,dates,path))
            seen[path] = {k:v[k] for k in FIELDS}
        rows.append((upper,path,seen[path],prices_at_delay))
    return rows


def merged(groups):
    pos = [0]*len(groups)
    out = []
    while True:
        source = [r[j] for j,r in zip(pos,groups,strict=True)]
        end = min(r[0] for r in source)
        path = tuple(r[1] for r in source)
        outcomes = {k:sum(r[2][k] for r in source) for k in FIELDS}
        prices = [tuple(map(sum,zip(*m,strict=True))) for m in zip(*(r[3] for r in source),strict=True)]
        out.append((end,path,outcomes,prices))
        if end==HOUR:
            break
        for j,r in enumerate(source):
            pos[j] += int(r[0]==end)
    return out


def analyze(groups,previous,baselines,keyed):
    series = merged(groups)
    check(previous["distinct_paths"]==len({v[1] for v in series}),"action support")
    for k in FIELDS:
        values = [v[2][k] for v in series]
        check((min(values),max(values))==tuple(map(F,previous["ranges"][k])),"archive range")
    out = dict(trace=root(serialize(series)),segments=len(series),configs={})
    check(220+2*33==286 and 55*32==1760,"metadata conventions")
    for ref in ("0","5"):
        baseline = baselines[ref]
        cost0 = F(baseline["user_cost"])+F(baseline["agent_cost"])
        score0 = F(baseline["net"])
        for extra in ((0,1760) if keyed else (0,)):
            for i,name in enumerate(MODES):
                rows = []
                for end,path,v,prices in series:
                    b = prices[i][1]-286+extra
                    r = prices[i][2]
                    delta = v["user_cost"]+v["agent_cost"]-cost0
                    rows.append((end,(v["net"]-score0,b,r,delta)))
                result = panel(rows)
                key = "base" if ref=="0" else "static"
                check(result["probes"]["zero"]["lengths"][2]==previous["wins_"+key+"_us"] and
                      result["probes"]["zero"]["lengths"][1]==previous["ties_"+key+"_us"],"win measure")
                out["configs"][f"{ref}/{extra}/{name}"] = result
    return out
