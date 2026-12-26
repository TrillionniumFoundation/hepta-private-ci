"""Native boundaries, stale snapshots, discontinuities and future perturbations."""
from copy import deepcopy
from datetime import datetime,timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import encoded,require
from delayed_actor import LOCK,RET,load,step
from quarter_bare import mapped


def check(child,native,retention):
    fds = []
    valid = rejected = corrupt = 0
    try:
        bit = mapped(native,LOCK,"delayed",fds)["delayed_read"]
        score = mapped(retention,RET,"retention",fds)["retention_score"]
        for n in range(33):
            for p in [1,20,100,999999,1000000]:
                for d in sorted({0,n*p-1,n*p,n*p+1,n*1000000}):
                    if 0<=d<=n*1000000:
                        require(bit(n,d,p)==int(d>=n*p),"boundary")
                        valid += 1
        bad = 2**64-1
        for args in [(0,1,1),(1,1000001,1),(32,32000001,1),(33,0,1),(1,0,0),
                     (1,0,1000001),(1,0,bad),(bad,0,1),(1,bad,1)]:
            require(bit(*args)==bad,"invalid")
            rejected += 1
        raw = (child/"start").read_bytes()
        pin = sha256(raw).hexdigest()
        def refuse(fn):
            try:
                fn()
            except ValueError:
                return
            raise AssertionError("accepted")
        refuse(lambda:load(raw+b" ",pin))
        d = load(raw,pin)
        base = datetime(2013,1,1)
        def run(state,h,x):
            t = (base+timedelta(hours=h)).strftime("%Y-%m-%dT%H")
            return step(state,state["index"],t,x,bit,score)
        run(d,0,5)
        refuse(lambda:run(d,0,7))
        refuse(lambda:run(d,-1,8))
        refuse(lambda:run(d,1,-1))
        refuse(lambda:run(d,1,1000001))
        run(d,1,50)
        run(d,167,7)
        out = run(d,168,80)
        require(d["settled"]==1 and out[9]==1 and d["fine"][1][-1]==75,"one exact update")
        out = run(d,170,51)
        require(d["settled"]==1 and d["expired"]==1 and out[9]==0,"gap")
        for update in [dict(peak=169),dict(index=2),dict(fine=[[]]*39),dict(expired=-1),
                       dict(cost=[0]*4),dict(queue=list(reversed(d["queue"]))),
                       dict(recent=[[[]]]+[[]]*39),dict(coarse=[[0]*33]+[[]]*7)]:
            data = encoded({**d,**update})
            refuse(lambda:load(data,sha256(data).hexdigest()))
            corrupt += 1
        # Change an actual hidden y at hour j. Its first public effect is exactly j+168.
        def replay(j):
            state = json.loads(raw)
            values = [(i*59)%307+1 for i in range(768)]
            if j is not None:
                values[j] = 999999
            result = []
            for hour in range(168,len(values)):
                act = run(state,hour,values[hour-168])
                result.append((act,sha256(encoded(state)).hexdigest()))
            return result
        orig = replay(None)
        pairs = 0
        for j in [168,173,299,391,561,599]:
            varied = replay(j)
            require(orig[:j]==varied[:j] and orig[j]!=varied[j],"nonanticipation")
            pairs += j
    finally:
        while fds:
            os.close(fds.pop())
    return dict(native=valid,rejected=rejected,malformed=corrupt,stale_digest=1,bad_observations=4,
                exact_and_skipped=2,changed_future=6,equal_prefix_steps=pairs)


if __name__=="__main__":
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
