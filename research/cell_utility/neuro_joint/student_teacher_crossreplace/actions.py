"""Bind the fixed estimates at the moment the final tool result arrives."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import encoded
from . import train as t

h,p,check,HERE = t.h,t.p,t.check,t.HERE
FILES = ("actions.py","score.py","test_score.py","models.json")


def identity(forecasts):
    return sha256(json.dumps(forecasts,default=str,separators=(",",":")).encode()).hexdigest()


def infer(x,tables):
    out = []
    for coarse,hist in tables:
        first = p.cell.predict(coarse,x.c)
        second = p.backoff(hist,x.history,first)
        check(sum(second)==1 and min(second)>0)
        out.append(tuple((q,q[-1]>=F(1,5)) for q in (first,second)))
    return out


class Device:
    def __init__(self,tables):
        self.tables = tables
        self.cache = {}
        self.digest = sha256()
        self.calls = 0

    def __call__(self,x):
        check(x.c==x.history//48)
        if x.history not in self.cache:
            values = infer(x,self.tables)
            self.cache[x.history] = identity(values),values
        label,forecasts = self.cache[x.history]
        self.digest.update(encoded([self.calls,x.history,label]))
        self.calls += 1
        return forecasts


def run(repo):
    files = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}
    raw,timing,models,sizes = t.run(repo)
    check(json.loads(encoded(raw))==json.loads((HERE/"models.json").read_bytes()))
    clocks = dict(fit=timing)
    records,groups = {},{}
    for domain in ("airline","retail"):
        tick = h.now()
        worker = Device(models)
        traces,meter = t.s.replay(repo,domain,False,worker)
        check(worker.calls==meter["steps"])
        groups[domain] = traces
        records[domain] = dict(queries=2*len(models)*worker.calls,cells=len(worker.cache),
                            sequence=worker.digest.hexdigest(),**meter)
        clocks[domain] = h.elapsed(tick)
    return dict(files=files,domains=records),clocks,groups,sizes


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
