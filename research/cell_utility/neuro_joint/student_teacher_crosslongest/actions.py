"""Emit one action vector for each local structural key before reading its next action."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from prefix import encoded

from . import train as fit
from ..student_teacher_crossreplace import actions as a

check,h,t,HERE = fit.check,fit.h,fit.t,fit.HERE
RULES = ("local","pure","two","threshold","anchor","base",*fit.old.LEVELS)
LENGTHS = ("missing",*fit.old.LEVELS)
FILES = ("actions.py","score.py","test_actions.py","models.json")


def decide(row,trigger):
    depth = max((j+1 for j,state in enumerate(row) if state),default=0)
    code = row[depth-1] if depth else 0
    local = code>=fit.LOCAL
    fixed = tuple(state>=fit.LOCAL for state in row)
    return (local,code>=fit.FOREIGN,code==fit.TWO,local and trigger,
            fixed[0] and trigger,trigger,*fixed),depth


def infer(keys,models,base):
    actions = [0]*len(RULES)
    lengths = [0]*len(LENGTHS)
    for i,(model,p) in enumerate(zip(models,base,strict=True)):
        row = [layer.get(k,0) for layer,k in zip(model,keys,strict=True)]
        bits,depth = decide(row,p[1][1])
        mask = 1<<i
        lengths[depth] |= mask
        for j,b in enumerate(bits):
            if b:
                actions[j] |= mask
    check(sum(lengths)==(1<<len(models))-1)
    return actions,lengths


class Router:
    def __init__(self,heads,models):
        self.heads = heads
        self.models = models
        self.calls = 0
        self.coarse = {}
        self.memo = {}
        self.old = sha256()
        self.digest = sha256()
        self.elapsed = [0,0]

    def __call__(self,x):
        if x.history not in self.coarse:
            base = a.infer(x,self.heads)
            self.coarse[x.history] = a.identity(base),base
        old,prob = self.coarse[x.history]
        self.old.update(encoded([self.calls,x.history,old]))
        if x.roles not in self.memo:
            start = h.now()
            actions = infer(fit.old.identifiers(x),self.models,prob)
            for i,duration in enumerate(h.elapsed(start)):
                self.elapsed[i] += duration
            self.memo[x.roles] = t.compact(actions),actions
        identity,row = self.memo[x.roles]
        self.digest.update(encoded([self.calls,x.roles.hex(),identity]))
        self.calls += 1
        return row


def run(repo):
    files = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}
    report,train,heads,models,sizes = fit.run(repo)
    check(json.loads((HERE/"models.json").read_bytes())==report)
    old = json.loads((t.HERE/"actions.json").read_bytes())["domains"]
    times,summary,data = dict(train=train),{},{}
    for d in fit.old.DOMAINS:
        start = h.now()
        router = Router(heads,models[d])
        series,meter = t.s.replay(repo,d,False,router)
        check(router.calls==meter["steps"] and router.old.hexdigest()==old[d]["sequence"])
        summary[d] = dict(signature=router.digest.hexdigest(),distinct=len(router.memo),
                        proposed=len(heads)*len(RULES)*router.calls,**meter)
        data[d] = series
        times[d] = dict(replay=h.elapsed(start),lookup=router.elapsed)
    return dict(files=files,summary=summary),times,data,sizes


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
