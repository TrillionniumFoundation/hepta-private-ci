"""HIA contribution and comparison kernels over the audited finite domain."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from quarter_bare import mapped
from sense_prepare import HERE,check,digest
from set_value_check import trial
from set_value_math import D,MASS

LOCK = "03f477880d8d80e503137628b101222eee087b4b9493000c4670b988b0cff769"
INVALID = 2**64-1


class Native:
    def __init__(self,folder):
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"set_value",self.fds)
            self.term_fn = ops["set_value_term"]
            self.length_fn = ops["set_value_length"]
            self.gate_fn = ops["set_value_admit"]
            self.calls = Counter()
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def term(self,q,k,m):
        value = self.term_fn(q,k,m)
        check(value!=INVALID and (k+m)*value==2*D*q,"term")
        self.calls["term"] += 1
        return value

    def order(self,value,k):
        rank = self.length_fn(value,k)
        check(rank!=INVALID and divmod(rank,16)==(value,12-k),"tie order")
        self.calls["order"] += 1
        return rank

    def admit(self,old,new,n,other_ok):
        v = self.gate_fn(old,new,n,int(other_ok))
        check(v!=INVALID and v==int(other_ok and new-old>=100*n),"decision")
        self.calls["gate"] += 1
        return bool(v)


def run(folder):
    api = Native(folder)
    try:
        t,s,g = api.term_fn,api.length_fn,api.gate_fn
        rejected = [t(MASS+1,12,12),t(1,13,1),t(0,0,1),t(1,1,13),t(0,1,0),s(D*MASS+1,0),
                    s(0,13),g(0,0,0,1),g(0,0,4097,0),g(10001,0,1,0),g(0,10001,1,1),g(0,0,1,2)]
        check(all(v==INVALID for v in rejected),"bounds")
        for m in range(1,13):
            for k in range(1,13):
                for q in (0,1,MASS//2,MASS-1,MASS):
                    api.term(q,k,m)
        for n in range(1,4097):
            for plus in (-1,0,1):
                for keep in (True,False):
                    api.admit(10*n,110*n+plus,n,keep)
        for k in range(13):
            for v in (0,1,D*MASS-1,D*MASS):
                api.order(v,k)
        result = trial(api)
        check(result==json.loads((HERE/"set_value_check.json").read_bytes()),"pure implementation")
        return dict(calls=api.calls,trial=result,rejected=len(rejected),manifest=LOCK,
             code={f:digest(HERE/f) for f in ("set_value_native.py","set_value_check.py",
                   "set_value_cells.hepta","set_value_math.py","quarter_bare.py")})
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
