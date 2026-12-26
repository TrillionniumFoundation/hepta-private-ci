"""Score first crossings only after the trajectory reports have been committed."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from statistics import median

from . import train as t

r,b,check = t.r,t.b,t.check
a = r.a
ANY,END,KNOWN = "ever","terminal","fixed_opt"
DRIFT = -F(47,2400)


def decisions(record,index):
    first,terminal,fixed = record
    check(0<=first<=r.CHECKS[-1] and 0<=terminal<4 and 0<=fixed<4)
    at = bool(terminal&(1<<index))
    ever = 0<first<=r.CHECKS[index]
    check(not at or ever)
    return {ANY:ever,END:at,KNOWN:bool(fixed&(1<<index))}


def mean(values):
    return sum(values,F(0))/len(values)


class Summary:
    def __init__(self):
        self.delta = []
        self.by_case = defaultdict(list)
        self.base = []
        self.panels = []
        self.errors = []
        self.adopted = 0
        self.first = []
        self.disappeared = self.saved = 0
        self.prefix = F(0)

    def add(self,records,margins,index,test):
        n = r.CHECKS[index]
        gaps = []
        wrong = 0
        for record,(label,base,gain) in zip(records,margins,strict=True):
            selection = decisions(record,index)
            install = selection[test]
            self.adopted += int(install)
            wrong += int(install and gain<=0)
            gap = gain if install else F(0)
            gaps.append(gap)
            self.base.append(base)
            self.by_case[label].append(gap)
            if test==ANY and install:
                self.first.append(record[0])
                self.disappeared += int(not selection[END])
                self.saved += n-record[0]
                self.prefix += gain*(n-record[0])
        self.errors.append(wrong)
        self.delta.extend(gaps)
        self.panels.append(mean(gaps))

    def report(self):
        x = mean(self.delta)
        check(x==mean(self.panels))
        better = sum(v>0 for v in self.delta)
        worse = sum(v<0 for v in self.delta)
        check(better+sum(self.errors)==self.adopted)
        times = None
        if self.first:
            times = dict(earliest=min(self.first),median=str(F(median(self.first))),latest=max(self.first),
                         reverted=self.disappeared,unused=self.saved,within_gain=str(self.prefix/len(self.delta)))
        return dict(net=str(mean(self.base)+x),delta=str(x),base=str(mean(self.base)),
                    better=better,worse=worse,worst=str(min(self.delta)),adopted=self.adopted,
                    nonpositive=sum(self.errors),error_panels=sum(v>0 for v in self.errors),
                    panels=len(self.panels),positions=len(self.delta),positive_panels=sum(x>0 for x in self.panels),
                    future_2048=str(x*2048),extreme=str(DRIFT*self.adopted/len(self.delta)),
                    by_case={k:str(mean(v)) for k,v in self.by_case.items()},times=times)


def billing(meter):
    events = meter["events"]
    scores = meter["bills"]
    anchor = scores[r.FIXED]["points"]
    out = {}
    for source,row in scores.items():
        counts = meter["counts"][source]
        check(sum(counts)==events and len(counts)==b.N)
        net = 100*row["correct"]-2*row["reads"]-row["color"]-row["joint"]
        check(row["points"]==net)
        out[source] = dict(teachers=sum(v>0 for v in counts),net=str(F(net,100*events)),
                           vs_fixed=str(F(net-anchor,100*events)))
    return out


def group_score(pop,seed,category,records):
    labels = {v:k for k,v in r.panel.CASES.items()}
    totals = defaultdict(Summary)
    @lru_cache(maxsize=None)
    def value(rate,size):
        table = pop.table(rate,size,F(0))
        label = labels[rate,size] if category==r.panel.STANDARD else "varied"
        return label,table[0],table[28]-table[0]
    check(len(records)==r.panel.COUNTS[category])
    for j,session in enumerate(records):
        cohort = r.panel.cohort(seed,category,j)
        check(session["source"]==b.o.p.n.root(cohort))
        margins = [value(rate,size) for slot,rate,size in cohort]
        for source in r.SOURCES:
            for mode in b.MODES:
                codes = session["choices"][source][mode]
                if source!=r.FIXED:
                    check(all(not v[-1] for v in codes))
                methods = (ANY,END,KNOWN) if source==r.FIXED else (ANY,END)
                for index,horizon in enumerate(r.CHECKS):
                    for method in methods:
                        key = f"{source}/{mode}/{horizon}/{method}"
                        totals[key].add(codes,margins,index,method)
    return {k:v.report() for k,v in totals.items()}


def run():
    data = (t.HERE/"selection.json").read_bytes()
    record = json.loads(data)
    check(record["files"]==t.identity())
    seed,digest = t.trial_seed()
    check(digest==record["seed"])
    pop = b.o.law.Population()
    results,expenses,criteria = {},{},{}
    for category in r.COHORTS:
        results[category] = group_score(pop,seed,category,record["panels"][category])
        expenses[category] = billing(record["meter"][category])
        primary = results[category][f"{r.REACTIVE}/{a.PRE}/512/{ANY}"]
        criteria[category] = dict(positive=F(primary["delta"])>0,
                                  observed=20*primary["error_panels"]<=primary["panels"])
    return dict(training=sha256(data).hexdigest(),results=results,billing=expenses,
                criteria=criteria,passed=all(all(v.values()) for v in criteria.values()))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
