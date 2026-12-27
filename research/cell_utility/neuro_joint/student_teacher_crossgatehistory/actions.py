"""Replay causal endpoint frames against frozen deployment gates."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from prefix import encoded

from . import receive as r
from ..student_teacher_crossreplace import actions as prior

check,h,t,HERE = r.check,r.h,r.t,r.HERE
FILES = ("receive.json","actions.py","score.py","test_score.py")


class Gate:
    def __init__(self,models,flags):
        self.models = models
        self.flags = flags
        self.memo = {}
        self.base = sha256()
        self.digest = sha256()
        self.calls = 0
        self.cost = [0,0]

    def __call__(self,x):
        code = x.history
        if code not in self.memo:
            estimates = prior.infer(x,self.models)
            identity = prior.identity(estimates)
            tick = h.now()
            states = bytes(r.stage(opinion[1][1],model[1].get(code),flags.get(code,0))
                           for opinion,model,flags in zip(estimates,self.models,self.flags,strict=True))
            for i,n in enumerate(h.elapsed(tick)):
                self.cost[i] += n
            self.memo[code] = identity,sha256(states).hexdigest(),states
        identity,digest,states = self.memo[code]
        self.base.update(encoded([self.calls,code,identity]))
        self.digest.update(encoded([self.calls,code,digest]))
        self.calls += 1
        return states


def run(repo):
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    evidence = (t.HERE/"actions.json").read_bytes()
    files["previous"] = sha256(evidence).hexdigest()
    old = json.loads(evidence)
    receipt,setup,models,masks = r.run(repo)
    check(json.loads((HERE/"receive.json").read_bytes())==receipt)
    records,events,clocks = {},{},dict(setup=setup)
    for d in r.DOMAINS:
        start = h.now()
        learner = Gate(models,masks[d])
        episodes,summary = t.s.replay(repo,d,False,learner)
        check(learner.base.hexdigest()==old["domains"][d]["sequence"])
        check(summary["steps"]==learner.calls)
        records[d] = dict(queries=learner.calls*len(models)*len(r.RULES),
                          distinct=len(learner.memo),digest=learner.digest.hexdigest(),**summary)
        events[d] = episodes
        clocks[d] = dict(total=h.elapsed(start),gates=learner.cost)
    return dict(inputs=files,domains=records),clocks,events


if __name__=="__main__":
    check(len(sys.argv)==3)
    t.deliver(*run(Path(sys.argv[2]))[:2])
