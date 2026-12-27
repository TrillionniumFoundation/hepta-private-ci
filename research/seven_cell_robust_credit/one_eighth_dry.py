"""The new estimator on previously exposed states. No fresh samples in this check."""
from collections import Counter
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import sys

from fresh_splice import COHORTS,LAWS,setup,wire,pin
from one_eighth import ORDER,Offset,combine,reduce_pair
from scale_audit import check
from strong_pair import proposal,protocol


def test(gen,src,native,other,offset,old,exposed):
    fd = []
    info = setup(gen,src,native,fd)
    seal = (old/"seal").read_bytes()
    check(seal==wire(protocol()))
    scoring = info[6](other,seal)
    tape = (old/"entropy").read_bytes()
    api = Offset(offset)
    ref = json.loads(gzip.decompress((old/"joint0000.gz").read_bytes()))
    alt = json.loads(gzip.decompress((exposed/"output0000.gz").read_bytes()))
    rows = []
    for i in range(64):
        pair = []
        for j in range(2):
            meta,world = proposal(info[0],tape,j,i)
            result = combine(meta,world,ORDER,info,scoring,api)
            for law in LAWS:
                r = result["laws"][law]
                old = ref[i][j]["laws"][law]
                check(r[ORDER[0]]==old[ORDER[0]] and r["unmixed"]==old[ORDER[1]])
                check(r["risk"]==alt[2*i+j][ORDER[1]][law])
                expected = Counter()
                for label,weight in (("unmixed",7),("risk",1)):
                    for x,n,p in r[label]:
                        expected[x,n] += weight*F(p)/8
                check(expected=={(x,n):F(p) for x,n,p in r[ORDER[1]]})
            pair.append(result)
        rows.append(reduce_pair(pair))
    info[-1]()
    t = info[7]
    check(t["risk_forward"]==t["interval_full"] and t["complete_conditional_PMFs"]==12*64)
    check(t["risk_abstain"]>0)
    api.close()
    return dict(pairs=len(rows),pmfs=t["complete_conditional_PMFs"],abstain=t["risk_abstain"],
                projection=pin(wire(rows)))


if __name__=="__main__":
    print(json.dumps(test(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
