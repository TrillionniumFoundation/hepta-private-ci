from fractions import Fraction as F
import numpy as np
from prefix import DOMAINS
from ..direct_queue.score import records,sumrows,frontier,intervals,totals
from ..direct_repeated.study import check


def evaluate(work,anchors,old):
    by_domain = {}
    for d in DOMAINS:
        tasks,fit,paths = work[d]
        rows = by_domain[d] = {k:records(tasks,choices,fit["order"][0])
                              for k,(_,choices,_) in paths.items()}
        total = totals(rows)
        check(total["worst"]==total[anchors[d]],"static anchor")
        for name,(costs,_,_) in paths.items():
            if "/" not in name:
                continue
            mode,lag,cap,rule = name.split("/")
            loss = total["worst"]["net"]-total[name]["net"]
            check(loss<=F(costs["spent10"],10),"realized budget")
            if cap=="0":
                check(total[name]==total["worst"],"zero limit")
            if cap=="None":
                reference = old["held"][d]["counts"][f"warm/{mode}/{lag}"]
                check(total[name]["solved"]==reference["solved"] and
                      str(total[name]["net"])==reference["net"] and
                      total[name]["service_us"]==reference["service_us"],"unlimited reference")
    rng = np.random.default_rng(91307)
    panels = {}
    for label in (*DOMAINS,"pooled"):
        domains = DOMAINS if label=="pooled" else (label,)
        groups = [by_domain[d] for d in domains]
        sums = {name:sumrows([r for rows in groups for r in rows[name]]) for name in groups[0]}
        bands = intervals(groups,sums,rng)
        ref = frontier(sums)
        table = {}
        for name,s in sums.items():
            table[name] = [s[k] for k in FIELDS]+[s["net"]-sums["worst"]["net"],
                          s["net"]-sums[ref["net"]]["net"],*bands[name]["solved"],*bands[name]["net"]]
        panels[label] = dict(references=ref,rows=table)
    return dict(columns=FIELDS+("net_minus_fallback","net_minus_champion","success_low","success_high",
                                 "net_low","net_high"),panels=panels)


FIELDS = ("calls","solved","nominal_fourth","last","switches","net","agent_cost","user_cost",
          "agent_cost_unavailable","user_cost_unavailable","wait_us","service_us")
