from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_probe.logs import PRICE,SLOT,prepare,summarize,placement,feed,answer,certificate,observe


def masses(rows):
    counts = [Counter(log for log,b,r,g in v) for v in rows]
    shared = counts[0]
    if sorted(shared.values())!=[1,4]:
        return dict(reference=sorted(shared.values()),match=False)
    rare,common = sorted(shared,key=shared.__getitem__)
    reports = [(row[rare],row[common],5-row[rare]-row[common]) for row in counts]
    return dict(reference=[1,4],frequencies=reports)


def recover(groups,rates,probe,reverse):
    a,b = [prepare(g,rates) for g in groups]
    symbols = tuple(summarize(t,len(a["times"]))[0][SLOT][1] for _,t in a["grid"])
    patterns = [symbols,*sorted(set(permutations(symbols))-{symbols})]
    delivery = [int(k>SLOT) for k in placement(a["times"],b["times"],0)]
    target = [t for w,t in b["grid"]]
    traces = [[feed((bytes([k]),),t,delivery) for t,k in zip(target,p,strict=True)] for p in patterns]
    (base,),control,_ = answer([target],[F(1)],reverse)
    def oracle(law):
        gains,table,_ = answer(traces,law,reverse)
        return [g-base-PRICE for g in gains],table
    t,_,policies,_ = certificate(len(patterns),oracle)
    check(t==F(probe["threshold"]) and len(policies)==1 and len(traces)==5,"prior law")
    channels = {}
    for name,table,listen in (("W",policies[0][-1],False),("H",control,True)):
        observed = [[observe(t,table=table,listen=listen) for t in v] for v in traces]
        info = masses(observed)
        check([F(sum(g-PRICE*(b+r) for h,b,r,g in v),5)-base for v in observed]==
              list(map(F,probe["records"]["local" if listen else "policy/0"]["net"])),"matched payoff")
        expected = [(1,4,0)]+([(0,3,2)] if listen else [(0,4,1)])*4
        info["match"] = info.get("frequencies")==expected
        info["paths"] = sum(map(len,observed))
        channels[name] = info
    return channels
