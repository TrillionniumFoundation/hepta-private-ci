"""Exercise the same HIA ranking object at both levels, including ties."""
from itertools import combinations_with_replacement,product
import json
import os
from pathlib import Path
import sys

from meter_source import check
from quarter_bare import mapped

KERNEL = "ffd6a1c56751f22be006e3e4bb5074999f830e33c1f258cc116ffc533289e30f"
MAX = 10**6
ABSENT = MAX+1
INVALID = 2**64-1


def test(folder):
    held = []
    total = rejected = 0
    try:
        rank = mapped(folder,KERNEL,"meter",held)["meter_rank"]
        for n in (3,5):
            for arr in combinations_with_replacement([0,1,9999,10000,500000,999999,MAX],n):
                for risk,penalty,h in product((0,1),(0,1),(ABSENT,0,1,10000,999999,MAX)):
                    base = [q for q in arr for _ in range(2)]
                    base += [arr[-1]]*n if risk else list(arr)
                    if h!=ABSENT:
                        base.extend([h]*3)
                    actual = rank(n,sum(arr),arr[-1],risk,h,penalty)
                    check(actual==sum(x+penalty*10000 for x in base),"rank sum")
                    total += 1
        for args in [(4,3,1,0,0,0),(3,2,3,0,0,0),(5,6,1,0,0,0),
                     (3,MAX+1,MAX+1,0,0,0),(3,0,0,2,0,0),(5,0,0,1,MAX+2,0),
                     (3,0,0,0,0,2),(5,INVALID,MAX,0,0,0),(INVALID,)*6]:
            check(rank(*args)==INVALID,"invalid rank input")
            rejected += 1
        return dict(kernel=KERNEL,valid=total,rejected=rejected)
    finally:
        while held:
            os.close(held.pop())


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
