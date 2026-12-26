"""Analytic integration over fresh training counts, conditional on earlier panel parameters."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from math import comb,prod
from pathlib import Path

from ..student_teacher_guard import evaluate as previous
from . import observe as o

p,check,law,g = o.power,o.check,o.law,previous.t
HERE = Path(__file__).parent
SIZE = 128
FILE_SET = ("PLAN.md","power.py","test_power.py","power.json","observe.py","test_observe.py",
            "evaluate.py","test_evaluate.py","../student_teacher_guard/selection.json",
            "../student_teacher_guard/law.py","../student_teacher_guard/protocol.py",
            "../student_teacher_guard/panel.py","../student_teacher_guard/evaluate.py")


def identity():
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILE_SET}


def all_profiles():
    raw = (g.HERE/"selection.json").read_bytes()
    data = json.loads(raw)
    check(data["files"]==g.identity())
    seed = (g.HERE/"seed.txt").read_bytes()
    check(data["seed"]==sha256(seed).hexdigest())
    prior = g.m.t.parse(seed)
    out = {}
    for name in (g.panel.STANDARD,g.panel.VARIED):
        cohorts = out[name] = []
        for k,row in enumerate(data["choices"][name]):
            specs = g.panel.cohort(prior,name,k)
            check(g.p.n.root(specs)==row["source"])
            order = bytes.fromhex(row["actions"]["sorted"]["blocks"])
            check(sorted(order)==list(range(48)))
            # Old route is a fixed reporting partition only. It has no effect on the local rule.
            cohorts.append(tuple(specs[i][1:] for i in order))
        check(len(cohorts)==16)
    return out


def mass(law,cutoff,n,mode,radius):
    # Independently enumerate every count triple, including all rejected cells.
    (_,d0),(_,d1),weights = p.setup(mode,radius)
    q,den = p.integers(law)
    threshold = prod(x**n0 for x,n0 in zip(weights,cutoff,strict=True))
    sums = Counter()
    for b in range(n+1):
        for s in range(n-b+1):
            c = n-b-s
            hits = comb(n,b)*comb(n-b,s)*q[0]**b*q[1]**s*q[2]**c
            value = weights[0]**b*weights[1]**s*weights[2]**c
            sums[(value>threshold)-(value<threshold)] += hits
    check(sums.total()==den**n)
    return F(sums[1],sums.total()),F(sums[0],sums.total())


def verify():
    check(json.loads((HERE/"power.json").read_bytes())==json.loads(json.dumps(p.table())))
    count = 0
    for mode in p.MODES:
        for radius in p.RADII:
            test = p.solve(SIZE,mode,radius)
            for param in (F(47,55)+radius,p.TARGET):
                probabilities = p.probabilities(param,mode)
                strict,tie = mass(probabilities,test.cutoff,SIZE,mode,radius)
                outcomes = test.apply(probabilities)
                check(outcomes==(strict,strict+tie*test.weight))
                if param==p.TARGET:
                    check(outcomes==(test.strict_power,test.power))
                else:
                    check(outcomes==(test.strict_risk,p.RISK))
                count += 1
    return count


def mean(values):
    return sum(values,F(0))/len(values)


def accounting(events,fee):
    # Every term is an expected change relative to always using the base action.
    # A zero-gain switch also counts against the error probability.
    check(len(events)==48)
    changes = [delta*prob for delta,prob in events]
    blocks = [changes[j:j+16] for j in (0,16,32)]
    errors = [prob for delta,prob in events if delta<=0]
    others = [prob for delta,prob in events if delta<0]
    positive = [prob for delta,prob in events if delta>0]
    groups = [mean(block) for block in blocks]
    gain = mean(changes)
    check(mean(groups)==gain)
    return dict(gain=gain,fee=fee,wrong=max(errors,default=F(0)),
                any_wrong=1-prod((1-v for v in errors),start=F(1)),
                injured=sum(others,F(0)),benefit=sum(positive,F(0)),
                any_injury=1-prod((1-v for v in others),start=F(1)),
                worst=min(changes),group_min=min(groups),group_max=max(groups),
                harmful_groups=sum(value<0 for value in groups),
                hidden_harm=sum(mean(row)>0 and min(row)<0 for row in blocks),
                short=gain*2048-fee,long=gain*65536-fee)


def aggregate(rows):
    names = ("gain","fee","injured","benefit","any_wrong","any_injury","short","long")
    values = {key:mean([row[key] for row in rows]) for key in names}
    values.update(worst=min(row["worst"] for row in rows),group_min=min(row["group_min"] for row in rows),
                  group_max=max(row["group_max"] for row in rows),
                  max_wrong=max(row["wrong"] for row in rows),max_any_wrong=max(row["any_wrong"] for row in rows))
    summary = {k:p.decimal(v) for k,v in values.items()}
    summary.update(harmful_groups=sum(row["harmful_groups"] for row in rows),
                   hidden_harm=sum(row["hidden_harm"] for row in rows),
                   positive_panels=sum(row["gain"]>0 for row in rows),
                   any_injury_possible=any(row["injured"]>0 for row in rows))
    return values,summary


class Population:
    def __init__(self):
        self.audit = o.Audit()

    @lru_cache
    def decision(self,rate,size,source,radius):
        ternary,fees = self.audit.model(rate,size)
        test = p.solve(SIZE,"reward" if source=="reward" else "intent",radius)
        law = ternary if source=="reward" else p.probabilities(F(256-rate,256),"intent")
        strict,randomized = test.apply(law)
        return strict,randomized,SIZE*fees[source]

    @lru_cache
    def change(self,spec,drift):
        return g.p.gain(self.audit.pop.table(*spec,drift))

    def score(self,cohorts,source,radius,drift,randomized):
        rows = []
        for panel in cohorts:
            payments = [self.decision(*spec,source,radius) for spec in panel]
            outcomes = [(self.change(spec,drift),row[randomized]) for spec,row in zip(panel,payments,strict=True)]
            rows.append(accounting(outcomes,mean([row[-1] for row in payments])))
        values,summary = aggregate(rows)
        if drift<=radius:
            check(values["max_any_wrong"]<=g.p.ALPHA and values["max_wrong"]<=p.RISK)
        return values,summary


def run():
    files = identity()
    analytic = verify()
    panels = all_profiles()
    policy = Population()
    results,criteria = {},{}
    for name,cohorts in panels.items():
        methods = results[name] = {}
        for radius in p.RADII:
            for drift in law.RATES:
                data = methods[f"{radius}/{drift}"] = {}
                for source in o.DISCLOSURES:
                    for coin in (False,True):
                        values,summary = policy.score(cohorts,source,radius,drift,coin)
                        data[source+("/randomized" if coin else "/strict")] = summary
                        if radius==drift==0 and source=="needed" and not coin:
                            criteria[name] = dict(positive=values["gain"]>0,billed=values["long"]>0,
                                                  within=values["max_any_wrong"]<=g.p.ALPHA)
    check(files==identity())
    return dict(files=files,criteria=criteria,passed=all(all(v.values()) for v in criteria.values()),
                profiles=len(set(owner for cohorts in panels.values() for row in cohorts for owner in row)),
                exhaustive=analytic,law=policy.audit.evidence,results=results)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
