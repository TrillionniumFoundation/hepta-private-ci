"""Two independently checkable transitions with pure host-side indexing."""
from itertools import product
import json
import sys

from exposure import CAP, REFUSE, TOP


def squares(i, v):
    if i > 65534 or v > 65534**2:
        return 2**32-1
    return v+2*i+1


def holdback(cash, low, high):
    if low > high or high > 65535**2 or cash > CAP or cash < high-low:
        return REFUSE
    return cash-(high-low)


def workload(k):
    m = 65535**2
    if k == "squares":
        args = list(product([0,1,2,127,255,65533,65534,65535,2**32-1],
                            [0,1,254**2,65534**2,65534**2+1,2**32-1]))
        args.extend((i,i*i) for i in range(0,65535,257))
        fn = squares
    else:
        assert k == "holdback"
        args = list(product([0,1,m-1,m,CAP-1,CAP,REFUSE,TOP],
                            [0,1,255**2,m,m+1,TOP], [0,1,255**2,m,m+1,TOP]))
        fn = holdback
    rows = [dict(function=k,arguments=list(u),expected=dict(status="returned",
                 values=[fn(*u)])) for u in args]
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=rows)


if __name__ == "__main__":
    print(json.dumps(workload(sys.argv[1]),separators=(",",":")))
