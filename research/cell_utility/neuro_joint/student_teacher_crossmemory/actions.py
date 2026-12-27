"""Run the authorized histories and bind every query to its prediction before scoring."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import encoded
from . import train

h,check,p,s,HERE = train.h,train.check,train.p,train.s,train.HERE
FILES = ("actions.py","score.py","test_score.py","models.json")


def signature(data):
    return sha256(json.dumps(data,sort_keys=True,default=str,separators=(",",":")).encode()).hexdigest()


def identifiers(d):
    return [(cohort,window,t) for cohort in train.prior.p.cohorts()[d]
            for window in p.WINDOWS for t in p.CHOICES]


class Router:
    def __init__(self,domain,models):
        self.ids = identifiers(domain)
        self.models = [models[k][w][i] for k,w,i in self.ids]
        self.cache = {}
        self.digest = sha256()
        self.calls = 0

    def __call__(self,x):
        signature_key = x.history,x.roles
        if signature_key not in self.cache:
            forecasts = [p.forecast(x,table) for table in self.models]
            self.cache[signature_key] = (signature(forecasts),forecasts)
        checksum,result = self.cache[signature_key]
        self.digest.update(encoded([self.calls,x.c,x.history,x.roles.hex(),x.local.hex(),checksum]))
        self.calls += 1
        return result


def run(repo):
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    record,models,clocks = train.run(repo)
    check(json.loads(encoded(record))==json.loads((HERE/"models.json").read_bytes()))
    results,samples,timing = {},{},dict(training=clocks)
    for domain in ("airline","retail"):
        tick = h.now()
        learner = Router(domain,models)
        episodes,meter = s.replay(repo,domain,False,learner)
        check(meter["steps"]==learner.calls)
        results[domain] = dict(proposed=learner.calls*len(learner.ids)*3,
             forecast=learner.digest.hexdigest(),applications=len(learner.ids),
             distinct_role_prefixes=len(learner.cache),**meter)
        samples[domain] = episodes
        timing[domain] = h.elapsed(tick)
    return dict(inputs=files,summary=results),samples,timing


if __name__=="__main__":
    check(len(sys.argv)==3)
    report,_,times = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
