"""Check convex integer sublevels, the deletion formula and keep/read nesting."""
from datetime import datetime
from itertools import product
import json
import os
from pathlib import Path
import sys

from cache_tasks import encoded,require
from delayed_actor import LOCK
from direct_actor import SIZES,proposals,restore
from quarter_bare import mapped
from hashlib import sha256


def run(path,checkpoint):
    fds = []
    evaluations = cases = omitted = 0
    try:
        f = mapped(path,LOCK,"delayed",fds)["delayed_read"]
        for m in range(6):
            for seq in product(range(4),repeat=m):
                for p in [1,2,3]:
                    cases += 1
                    subset = []
                    old = None
                    for x in range(7):
                        errors = [abs(x-z) for z in seq]
                        n = max(0,m-1)
                        worst = sum(errors)-min(errors,default=0)
                        values = [sum(v for j,v in enumerate(errors) if i!=j) for i in range(m)]
                        require(worst==max(values,default=0),"extreme omission")
                        omitted += m
                        flag = f(n,worst,p)
                        require(flag==int(worst>=p*n) and flag>=f(m,sum(errors),p),"nesting")
                        if not flag:
                            subset.append(x)
                        if old is not None:
                            require(abs(old-worst)<=n,"one-step bound")
                        old = worst
                        evaluations += 1
                    require(not subset or len(subset)==subset[-1]-subset[0]+1,"interval")
        bank = {k:[[] for _ in range(n)] for k,n in SIZES.items()}
        t = datetime(2023,12,31,23)
        for x in range(23):
            a = proposals(bank,t,x,2,f)
            require(a[0]==1,"protected empty or large")
            require(a[-1]==0 if x==0 else a[6]==0,"first self and latest")
        require(bank["type"][47]==list(range(7,23)) and bank["weekday"][167]==bank["hour"][23],"age")
        payload = json.loads(checkpoint.read_bytes())
        for key,value in [("type",[]),("errors",[[0]*17]+[[]]*47),
                          ("hour",[[True]]+[[]]*23),("weekday",[[1000001]]+[[]]*167)]:
            problem = {**payload,"local":{**payload["local"],key:value}}
            raw = encoded(problem)
            try:
                restore(raw,sha256(raw).hexdigest())
            except ValueError:
                continue
            raise AssertionError("malformed history")
    finally:
        while fds:
            os.close(fds.pop())
    return dict(intervals=cases,points=evaluations,checked_omissions=omitted,
                bad_states=4,calendar_steps=23)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
