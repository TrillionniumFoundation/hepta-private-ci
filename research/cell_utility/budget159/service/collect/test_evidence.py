"""Reconstruct both decisions and net scores from the two published receipts."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from .collect import reconstruct
from .protocol import HERE,GROUPS,M,OBS,sign,WAIT,check,pins,B,PREFIX,FULL_CUT,FULL_START
from ..trial.account import SCALE


def verify(history,future):
    check(future['cases']==32768 and future['history']==sha256(history).hexdigest())
    source=json.loads(history)
    check(source['pins']==pins())
    for i,group in enumerate(GROUPS):
        a=source[group]
        pool,arms=reconstruct(a['frames'],group)
        check(arms==a["arms"] and pool.advance==a["advance"])
        check(all(arms[k]==future[group]["choices"][k] for k in arms))
        check(len(set(x[0] for x in a["digests"]))==M)
        mode=a["scores"]["adaptive"]
        usage=a["meter"]
        count=M*(B if pool.advance else PREFIX)
        check(count+usage["failed"]==usage["attempts"])
        check(usage["total_calls"]==usage["arrivals"]+6*usage["attempts"])
        check(usage["arrivals"]==sum(x["tasks"] for x in a["members"]))
        check(mode["total_mean_800"]==800*(2*usage["successes"]-count)-usage["fee_units"])
        check(mode["at_zero"]==sum(x["at_zero"] for x in a["members"]))
        check(mode["max_total"]>=mode["at_zero"])
        check(mode["per_task"]==mode["max_total"]/(usage["arrivals"]*SCALE))
        if pool.advance:
            check(len(pool.counts)==M and len(pool.early)==M)
            raw=sum(pool.counts.values())
            first=sum(pool.early.values())
            for j in range(M):
                for v in (-1,1):
                    k=pool.counts[j]+v
                    if pool.early[j]<=k<=pool.early[j]+B-PREFIX:
                        # A single flipped normalized label outside the pilot.
                        check(4*sign(B*M,raw+v,FULL_CUT)==arms["primary"])
            check(4*sign(PREFIX*M,first,FULL_START)==arms["primary"])
        check(future[group]["joint_pass"] and arms["primary"]==(4,-4,0)[i])
        check(all(arms["without_"+str(j)]==arms["primary"] for j in range(M)))


class Evidence(unittest.TestCase):
    def test_history(self):
        verify((HERE/"history.json").read_bytes(),json.loads((HERE/"future.json").read_bytes()))
