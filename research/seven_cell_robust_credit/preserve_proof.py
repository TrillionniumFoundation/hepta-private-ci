"""Truth-table proof for five labels; compare the complete 11-output bit mask space to HIA."""
import json
import os
from itertools import product
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest

PLAN="abf46da5fdeae198c791911956d6a2f43bb85b90e5ca32d0aec2c5baf028d6c4"
LOCK="df2c6f2e6c121487100451ff8e9e38d7dd4aae1048e4868a6459e6764d947078"


def guard(folder,owned):
    check(digest(HERE/"PRESERVE_PLAN.md")==PLAN,"definition")
    return mapped(folder,LOCK,"preserve",owned)["set_allowed"]


def formula(a,d,b):
    legal=(a==d or a.bit_count()<2) and not d&b&~a
    return int(legal)+2*int(d.bit_count()>=2)


def run(folder):
    owned=[]
    try:
        gate=guard(folder,owned)
        verdicts=0
        legal=0
        for a,d,b in product(range(32),repeat=3):
            outcomes=[]
            for truth in range(32):
                preserve=truth!=a or truth.bit_count()<2 or d==truth
                subset=bool(a&b&~truth) or not d&b&~truth
                outcomes.append(preserve and subset)
            ref=formula(a,d,b)
            check(bool(ref&1)==all(outcomes),"necessity and sufficiency")
            check(gate(a,d,b)==ref,"small label domain")
            verdicts+=len(outcomes)
        for a in range(2048):
            for d in range(2048):
                v=gate(a,d,7)
                if v!=formula(a,d,7):
                    raise ValueError("full masks")
                legal+=v&1
        faults=0
        for i in range(3):
            for bad in (2048,1<<60,(1<<64)-1):
                row=[0,0,7]
                row[i]=bad
                check(gate(*row)==(1<<64)-1,"invalid input")
                faults+=1
        # Exact count by the number of possible new booking subsets.
        combinations=2048-12+9*256+3*512
        check(legal==combinations,"allowed decisions")
        return dict(source=digest(Path(__file__)),library=LOCK,plan=PLAN,five_label_comparisons=verdicts,
                    small_calls=32**3,whole_calls=2048**2,legal=legal,errors_refused=faults)
    finally:
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
