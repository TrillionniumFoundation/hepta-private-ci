"""Certify the fixed-horizon minimax test and the separate anytime update."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod

from . import frontier as f

x,p,check = f.x,f.p,f.check
HERE = x.HERE
N = 128
FILES = ("verified.json","frontier.py","test_frontier.py","evaluate.py","test_evaluate.py",
         "../student_teacher_passive/results.json","../student_teacher_owner/power.json")


def identity():
    return {path:sha256((HERE/path).read_bytes()).hexdigest() for path in FILES}


class Evidence:
    def __init__(self,mode,bound):
        self.mode = mode
        self.test = bound
        self.counts = {k:0 for k in x.letters(mode)}
        self.steps = {k:x.a.factor(x.likelihood(k,mode)) for k in self.counts}
        self.terminal = prod(w**n for w,n in zip(self.steps.values(),bound.critical,strict=True))
        self.value,self.first,self.used = F(1),0,0
        self.ready = True

    def observe(self,index,trace,permission,success_permission):
        try:
            check(self.ready and self.used+1==index<=sum(self.test.critical))
            tag = x.project(trace,self.mode,permission,success_permission)
            self.value *= self.steps[tag]
            self.counts[tag] += 1
            self.used += 1
            if self.value>=960 and not self.first:
                self.first = index
        except Exception:
            self.ready = False
            raise

    def fixed(self):
        check(self.ready and self.used==sum(self.test.critical))
        return self.value>self.terminal,self.value==self.terminal


def run():
    files = identity()
    audit = json.loads((HERE/"verified.json").read_bytes())
    check(audit["files"]==x.identity() and audit["passed"] and audit["vertices"]==81)
    check(audit["bank"]["events"]==132*3024)
    estimates,report = {},{}
    for mode in x.MODES:
        test = estimates[mode] = f.solve(N,mode)
        check(test.risk<p.RISK<=test.risk+test.tied_risk)
        risk = test.risk+test.share*test.tied_risk
        check(risk==p.RISK)
        runtime = Evidence(mode,test)
        check(test.randomized-test.strict==runtime.terminal*(p.RISK-test.risk))
        report[mode] = dict(test.report(),symbols=list(runtime.counts),cutoff=str(runtime.terminal),
                            strict_risk_fraction=str(test.risk),tie_fraction=str(test.tied_risk),
                            strict_power_fraction=str(test.strict),power_fraction=str(test.randomized))
    controls = {}
    for mode in x.bank.MODES:
        base = x.a.one.solve(N,mode,F(0))
        check(estimates[mode].randomized<=base.power)
        controls[mode] = base.report()
    best = p.solve(N,"intent",F(0))
    check(estimates[x.FIRST].randomized<=estimates[x.PRE].randomized<=estimates[x.POST].randomized<=best.power)
    check(files==identity())
    return dict(files=files,risk=str(p.RISK),n=N,minimax=report,teacher_zero=controls,intent=best.report())


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
