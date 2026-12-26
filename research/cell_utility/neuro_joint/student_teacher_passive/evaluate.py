"""Price all five disclosure modes on the same event law and independently replay every local counter state."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_owner import evaluate as owner
from . import capture as c

l,o,p,obs,check = c.l,c.o,c.p,c.obs,c.check
HERE = Path(__file__).parent
METHODS = (*obs.MODES,*o.DISCLOSURES)
FILES = ("PLAN.md","observer.py","test_observer.py","likelihood.py","test_likelihood.py",
         "capture.py","test_capture.py","evaluate.py","test_evaluate.py",
         "../student_teacher_owner/results.json","../student_teacher_owner/power.py",
         "../student_teacher_owner/evaluate.py","../student_teacher_guard/selection.json")


def identity():
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}


def verify_counts(survey):
    out = {}
    for mode,table in zip(obs.MODES,survey.traces,strict=True):
        examples = {}
        for row in table.values():
            examples.setdefault(row.label,tuple(bytes([b]) for b in row.packet))
        policies = {}
        for radius in p.RADII:
            test = l.solve(obs.COUNT,mode,radius)
            policies[radius] = ({(b,s) for b,s,_ in test.certain},{(b,s) for b,s,_ in test.frontier})
        n = 0
        for blind in range(obs.COUNT+1):
            for shared in range(obs.COUNT+1-blind):
                counts = (blind,shared,obs.COUNT-blind-shared)
                collector = obs.Collector(mode,True,mode==obs.FEEDBACK)
                for label,count in enumerate(counts):
                    for _ in range(count):
                        c.replay(examples[label],collector)
                check(collector.counts()==counts)
                for radius,(certain,frontier) in policies.items():
                    choice,tie = l.decide(collector,radius)
                    check((choice==28)==((blind,shared) in certain) and tie==((blind,shared) in frontier))
                collector.revoke()
                check(not any(collector.totals))
                n += 1
        out[mode] = n
    return out


def interpolate(blind,color,fraction):
    return tuple((1-fraction)*a+fraction*b for a,b in zip(blind,color,strict=True))


def fee(costs,base):
    return F(costs["bill"]-base["bill"],100)-(costs["ok"]-base["ok"])


def breakeven(values,reference):
    return {key:p.decimal((values[key]-reference[key])/obs.COUNT) for key in ("short","long")}


class Integrated:
    def __init__(self,survey,reference):
        self.survey,self.source = survey,reference
        self.history = {k:tuple(map(F,row)) for k,row in reference["law"]["costs"].items()}

    @lru_cache(maxsize=None)
    def costs(self,spec):
        rate,size = spec
        f = F(rate,256)
        u,v = self.survey.units[None],self.survey.units[size]
        combined = {key:{j:(1-f)*u[key][j]+f*v[key][j] for j in u[key]} for key in METHODS}
        for key in METHODS:
            row = combined[key]
            row["fee"] = fee(row,combined[obs.TRAJECTORY])
        old = interpolate(self.history["None"],self.history[str(size)],f)
        for key,prior in zip(o.DISCLOSURES,old[3:],strict=True):
            check(combined[key]["fee"]==prior/100)
        return combined

    @lru_cache(maxsize=None)
    def adoption(self,spec,mode,radius):
        rate,size = spec
        f = F(rate,256)
        if mode in obs.MODES:
            residual = F(o.law.fields(size)[0,0,0],o.law.z.DEN)**3/12
            law = l.probabilities(1-f,mode,residual)
            test = l.solve(obs.COUNT,mode,radius)
        elif mode in o.BOTH:
            law = p.probabilities(1-f,"intent")
            test = p.solve(obs.COUNT,"intent",radius)
        else:
            check(mode=="reward")
            law = interpolate(self.history["None"],self.history[str(size)],f)[:3]
            test = p.solve(obs.COUNT,"reward",radius)
        return test.apply(law)

    @lru_cache(maxsize=None)
    def difference(self,spec,shift):
        return o.p.gain(self.survey.pop.table(*spec,shift))

    def average_cost(self,panels):
        people = sum(panels,())
        return {key:{field:p.decimal(obs.COUNT*owner.mean([self.costs(person)[key][field] for person in people]))
                     for field in self.costs(people[0])[key]} for key in METHODS}

    def price(self,panels,mode,radius,shift,coin):
        rows = []
        for panel in panels:
            entries = [(self.difference(spec,shift),self.adoption(spec,mode,radius)[coin]) for spec in panel]
            expense = obs.COUNT*owner.mean([self.costs(spec)[mode]["fee"] for spec in panel])
            rows.append(owner.accounting(entries,expense))
        return owner.aggregate(rows)

    def score(self,panels,group):
        results,criteria = {},{}
        for radius in p.RADII:
            for shift in o.law.RATES:
                label = f"{radius}/{shift}"
                current = results[label] = {}
                for coin in (False,True):
                    tag = "randomized" if coin else "strict"
                    base = None
                    for mode in METHODS:
                        key = mode+"/"+tag
                        metrics,summary = self.price(panels,mode,radius,shift,coin)
                        if shift<=radius:
                            check(metrics["max_wrong"]<=p.RISK and metrics["max_any_wrong"]<=F(1,20))
                        if mode in o.DISCLOSURES:
                            check(summary==self.source["results"][group][label][key])
                        if mode==obs.TRAJECTORY:
                            base = metrics
                        if radius==shift==0 and not coin and mode=="needed":
                            criteria = dict(positive=base["gain"]>0,protected=base["max_any_wrong"]<=F(1,20),
                                            improved=base["short"]>metrics["short"])
                        current[key] = dict(summary,per_event_room=breakeven(metrics,base))
        return results,criteria


def run():
    files = identity()
    source = json.loads((owner.HERE/"results.json").read_bytes())
    check(source["files"]==owner.identity())
    panels = owner.all_profiles()
    survey = c.Survey()
    power = l.audit()
    checks = verify_counts(survey)
    integration = Integrated(survey,source)
    cost,results,goals = {},{},{}
    for label,cohorts in panels.items():
        cost[label] = integration.average_cost(cohorts)
        results[label],goals[label] = integration.score(cohorts,label)
    check(files==identity())
    report = dict(files=files,checks=checks,observations=survey.report,power=power,cost=cost,results=results,
                  criteria=goals,passed=all(all(row.values()) for row in goals.values()))
    return report,survey.times


if __name__=="__main__":
    report,times = run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open("x") as f:
            print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(report,sort_keys=True,indent=2))
