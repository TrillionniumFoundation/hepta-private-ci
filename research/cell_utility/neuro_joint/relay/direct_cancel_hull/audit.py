from collections import Counter
from fractions import Fraction as F
from ..direct_cancel_graph.edges import CELLS
from ..direct_cancel_graph.replay import PANELS
from ..direct_cancel_value.replay import q
from ..direct_repeated.study import check
from .transport import components,verify


def distance(a,b):
    return sum((x-y)**2 for x,y in zip(a,b,strict=True))


def evaluate(streams,traces,bills):
    out = {}
    for name in PANELS:
        rows = [(c,k,case) for c in CELLS for _,k,u,case in streams[name,c]]
        cases = [case for c,k,case in rows]
        bases = [case.base for case in cases]
        tag = name+"/batch/ring/greedy"
        inputs,prior,corrected,floor = traces[tag]
        check(inputs==[(c,k) for c,k,case in rows],"alignment")
        dense = traces[name+"/batch/dense/greedy"][1]
        summary = Counter()
        phases = Counter()
        lower = higher = dense_cap = F(0)
        for ids,atoms in components(cases):
            ok,report = verify(ids,atoms,bases,corrected)
            phases[report.pop("phase")] += 1
            summary["components"] += 1
            summary["max_size"] = max(summary["max_size"],len(ids))
            summary["max_core"] = max(summary["max_core"],report["core"])
            summary["max_shared"] = max(summary["max_shared"],report["shared"])
            summary["multi"] += int(len(ids)>1)
            summary.update(report)
            direct = sum(distance(prior[i],corrected[i]) for i in ids)
            relaxed = sum(distance(prior[i],dense[i]) for i in ids)
            check(direct<=relaxed,"dense upper")
            lower += direct
            higher += direct if ok else relaxed
            dense_cap += relaxed
            summary["unresolved"] += int(not ok)
            summary["unresolved_tasks"] += len(ids)*int(not ok)
            summary["positive"] += int(bool(direct))
        check(lower==floor and q(lower)==bills[tag]["floor"],"prior")
        wire = bills[tag]["wire"]
        out[name] = dict(summary,tasks=len(inputs),phases=phases,lower=q(lower),upper=q(higher),
                         dense_upper=q(dense_cap),gap=q(higher-lower),sharp=lower==higher,
                         wire=wire,max_per_byte=q(higher/wire))
    return out
