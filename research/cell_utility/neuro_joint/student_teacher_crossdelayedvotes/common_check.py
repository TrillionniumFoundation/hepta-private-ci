"""Exact weighted bounds on mixtures of whole candidates for all six prices."""
from .mix_check import menus
from .validate_prices import HERE,valid
from fractions import Fraction as F
from hashlib import sha256
from time import process_time_ns,perf_counter_ns
from pathlib import Path
from collections import Counter
import numpy as np
import json
import resource
import sys


def verify(rows,candidates,opponents,record,counts):
    target=F(record["upper"])
    p=F(record["forward"])
    valid(0<=p<=1)
    table=np.asarray(rows,dtype=np.int64)
    opponents_array=table[:,opponents]
    bounds=[]
    evidence=dict(record["proofs"])
    valid(len(evidence)==len(record["proofs"]) and set(evidence)<=set(candidates))
    universe=set(opponents)
    for i in candidates:
        if i not in evidence:
            gap=table[:,i:i+1]-opponents_array
            cheap=np.min(gap[:,:,2:],axis=2)>=0
            worst=[int(gap[j,cheap[j],0].min()) for j in (0,1)]
            bounds.append(p*worst[0]+(1-p)*worst[1])
            counts["per_direction"]+=1
            continue
        marginal=[F(0),F(0)]
        cap=F(0)
        cost=[F(0)]*6
        for direction,peer,weight in evidence[i]:
            valid(direction in (0,1) and peer in universe and F(weight)>0)
            w=F(weight)
            proposal=rows[direction][i]
            rival=rows[direction][peer]
            marginal[direction]+=w
            cap+=w*(proposal[0]-rival[0])
            for j in range(6):
                cost[j]+=w*(proposal[j+2]-rival[j+2])
        valid(marginal==[p,1-p] and min(cost)>=0)
        bounds.append(cap)
        counts["joint"]+=1
    valid(max(bounds)==target)
    counts["strict_upper"]+=int(target<0)
    counts["nonpositive"]+=int(target<=0)


def main(out):
    start,cpu=perf_counter_ns(),process_time_ns()
    ledger=(HERE/"common.json").read_bytes()
    report=json.loads(ledger)
    counts=Counter()
    for key,rows,candidates,rivals in menus():
        item=report.pop(key)
        if not candidates:
            valid(item is None)
            counts["empty"]+=1
            continue
        verify(rows,candidates,rivals,item,counts)
    valid(not report)
    payload=dict(sha256=sha256(ledger).hexdigest(),counts=dict(counts),
                 cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (out/"common_verified.json").open("x") as f:
        print(json.dumps(payload,sort_keys=True),file=f)
    print(payload)


if __name__=="__main__":
    main(Path(sys.argv[2]))
