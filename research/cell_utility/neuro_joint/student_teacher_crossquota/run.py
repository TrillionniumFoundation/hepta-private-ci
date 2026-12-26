"""No random stream, trajectories, sampled actions or rewards are read."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from . import integral as h

HERE=Path(__file__).parent
INPUT=HERE.parent/"student_teacher_crossmix"/"evaluation.json"
check=h.check


def compute():
    start=process_time_ns(),perf_counter_ns()
    data=INPUT.read_bytes()
    verified=json.loads((INPUT.parent/"audit.json").read_bytes())
    check(sha256(data).hexdigest()==verified["source"])
    table,total=h.profiles(json.loads(data))
    checks=[]
    for q in (1,2,3):
        for count in (1,3):
            slow=h.direct(q,table,total,count)
            fast,_=h.shuffled(q,table,total,count)
            check(slow==fast)
            checks.append(dict(quota=q,devices=count,rate=str(slow)))
    synced=[F(h.maximum(table,[j]),total) for j in range(4)]
    offset=[F(h.maximum(table,[(j+t)%4 for t in range(3)]),3*total) for j in range(4)]
    known=sum(synced)/4
    staggered=sum(offset)/4
    common=F(h.maximum(table,range(4)),4*total)
    lower,L=h.shuffled(128,table,total,3)
    upper,U=h.shuffled(128,table,total,1)
    check(common<=lower<=upper<=known and common<=staggered<=known)
    result=dict(input=verified["source"],direct=checks,quota=128,common=str(common),
                available=[[h.undominated(row),row] for row in table],denominator=total,
                aligned=dict(per_phase=list(map(str,synced)),mean=str(known)),
                offset=dict(per_phase=list(map(str,offset)),shared=str(staggered),loss=str(known-staggered)),
                shuffled=dict(one_history_shared_lower=str(lower),private=str(upper),
                              extra_lower=str(lower-common),extra_upper=str(upper-common),width=str(upper-lower),
                              private_parts=U,shared_parts=L))
    return result,dict(total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,clocks=compute()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
