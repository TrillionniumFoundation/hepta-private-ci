"""Cross-check accepted and refused aggregated square sums up to the 16k-dimensional cap."""
import json
from itertools import product
from exposure import CAP,REFUSE,TOP


def debit(cash,low,high):
    if not 0 <= low <= high <= CAP or not high-low<=cash<=CAP:
        return REFUSE
    return cash-(high-low)


def workload(full=False):
    q = (0,1,255**2,65535**2,65535**2+1, CAP-1,CAP,REFUSE,TOP)
    if not full:
        q = (0,1,65535**2,65535**2+1,CAP-1,CAP,TOP)
    cases = [dict(function="holdbatch",arguments=list(u),expected=dict(status="returned",
                  values=[debit(*u)])) for u in product(q,repeat=3)]
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))
