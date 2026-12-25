"""Exposure transition, expressed using both endpoints of the target box."""
import json
from itertools import product

CAP = 16000*65535**2
REFUSE = CAP+1
TOP = 2**64-1


def exposure(cash, span, old, new):
    if span not in (255,65535) or not 0 <= cash <= CAP or not 0 <= min(old,new) <= max(old,new) <= span:
        return REFUSE
    worst = max((new-t)**2-(old-t)**2 for t in (0,span))
    return cash-worst if worst <= cash else REFUSE


def workload():
    values = []
    for s in (255,65535):
        for a,b in product((0,1,s//2,s-1,s),repeat=2):
            due = CAP-exposure(CAP,s,a,b)
            for cash in (0,max(0,due-1),due,due+1,CAP,REFUSE,TOP):
                values.append((cash,s,a,b))
        values.extend((CAP,s,a,b) for a,b in product((0,s,s+1,TOP),repeat=2))
    values.extend((0,s,0,0) for s in (0,1,254,256,65534,65536,TOP))
    rows = [dict(function="exposure", arguments=list(v), expected=dict(status="returned",
                 values=[exposure(*v)])) for v in values]
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=rows)


if __name__ == "__main__":
    print(json.dumps(workload(),separators=(",",":")))
