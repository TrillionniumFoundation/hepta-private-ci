"""Upper bounds. These computations intentionally use disclosed outcomes, never labels for fitting."""
from collections import Counter
from itertools import product
import json

from price_memory_review import FIXED,check,total
from price_dual_capacity import advance,table
from week_share_review import ARMS,WIDTH,cases,width_arm

LABELS = ("retention","coverage")


def prepare(label,arms):
    rows,_ = cases(label)
    best = min(FIXED,key=lambda k:(total(rows,k,0),-total(rows,k,1),k))
    bound = min(total(rows,k,0) for k in (best,"G")),max(total(rows,k,1) for k in (best,"G"))
    waves = []
    frontier = {(0,0):0}
    for i in (0,10,20):
        fresh = rows[i:i+10]
        caps = [r["G"][0] for r in fresh]
        options = [{tuple(r[k][:2]) for k in arms} for r in fresh]
        block = table(options,caps)
        frontier = advance(frontier,{key:l for key,l in block.items() if l<sum(caps)})
        waves.append({k:(total(fresh,k,0),total(fresh,k,1),sum(r[k][0]<r["G"][0] for r in fresh))
                      for k in (*arms,"G")})
    counts = [w for (w,hits),loss in frontier.items() if hits>=bound[1] and loss<bound[0]]
    group = dict(eligible_max_wins=max(counts,default=None),
                 any_max_wins=sum(min(v[k][0] for k in arms)<v["G"][0] for v in rows),
                 floor=sum(min(v[k][0] for k in arms) for v in rows))
    return waves,bound,group


def status(study,path):
    waves,(loss,hits),_ = study
    chosen = [v[k] for v,k in zip(waves,path,strict=True)]
    l,h,w = [sum(v) for v in zip(*chosen,strict=True)]
    passed = w>=24 and h>=hits and l<loss and all(x[0]<v["G"][0] for x,v in zip(chosen,waves,strict=True))
    better = all(chosen[i][0]<waves[i][path[i-1]][0] and chosen[i][1]>=waves[i][path[i-1]][1]
                 for i in (1,2))
    return w,passed,better


def study(arms):
    trials = {k:prepare(k,arms) for k in LABELS}
    totals = {k:Counter() for k in (*LABELS,"both")}
    for path in product(arms,repeat=3):
        result = {k:status(v,path) for k,v in trials.items()}
        result["both"] = (min(v[0] for v in result.values()),all(v[1] for v in result.values()),
                          all(v[2] for v in result.values()))
        for k,(w,ok,better) in result.items():
            t = totals[k]
            t.update(paths=1,passes=int(ok),two_improvements=int(better),both_conditions=int(ok and better))
            t["max_wins"] = max(t["max_wins"],w)
    for k,v in trials.items():
        check(totals[k]["max_wins"]<=v[2]["any_max_wins"])
    return dict(phase=totals,by_group={k:v[2] for k,v in trials.items()})


if __name__=="__main__":
    print(json.dumps(dict(slow=study([width_arm(k) for k in WIDTH]),all=study(ARMS)),
                     sort_keys=True,indent=2))
