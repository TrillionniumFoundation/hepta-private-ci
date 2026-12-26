"""Use the public, audited event projection. The assignment mechanism never enters the learner."""
from collections import Counter
from random import Random

from . import audit as b

a,check,panel = b.a,b.check,b.o.law.panel
FIXED,RANDOM,CYCLE,REACTIVE = SOURCES = ("fixed","uniform","cycle","reactive")
COHORTS = (panel.STANDARD,panel.VARIED)
CHECKS = a.LOOKS


def source(seed,category,index,slot,tag):
    return Random(f"anonymous-anytime-v1/{seed}/{category}/{index}/{slot}/{tag}")


class Meter:
    def __init__(self):
        self.bills = {key:Counter() for key in SOURCES}
        self.teachers = {key:[0]*b.N for key in SOURCES}
        self.peak = {key:0 for key in b.MODES}
        self.observed = {key:0 for key in b.MODES}

    def add(self,name,teacher,bill):
        ok,reads,query,item = bill
        row = self.bills[name]
        row["correct"] += ok
        row["reads"] += reads
        row["color"] += query
        row["joint"] += item
        self.teachers[name][teacher] += 1

    def summary(self,events):
        for key,row in self.bills.items():
            check(sum(self.teachers[key])==events)
            row["points"] = 100*row["correct"]-2*row["reads"]-row["color"]-row["joint"]
        check(set(self.observed.values())=={4*events})
        return dict(bills=self.bills,counts=self.teachers,events=events,observed=self.observed,
                    peak_integer_bytes=self.peak,additional_information_calls=0,network_bytes=0)


def play(sequence,teacher_rng,meter):
    shift = teacher_rng.randrange(b.N)
    reactive = teacher_rng.randrange(b.N)
    teams = {key:[a.Stream(mode) for mode in b.MODES] for key in SOURCES}
    logs = {key:[[0,0,0] for mode in b.MODES] for key in SOURCES}
    length = 0
    for i,records in enumerate(sequence,1):
        # Select teachers from independent randomness, a clock, or the last completed public code.
        actors = 0,teacher_rng.randrange(b.N),(shift+i-1)%b.N,reactive
        for key,actor in zip(SOURCES,actors,strict=True):
            entry = records[actor]
            for j,stream in enumerate(teams[key]):
                stream.update(i,entry[j])
                if i in CHECKS:
                    bit = 1<<CHECKS.index(i)
                    if stream.current():
                        logs[key][j][1] |= bit
                    if key==FIXED and stream.fixed_teacher():
                        logs[key][j][2] |= bit
            if key==REACTIVE:
                # Only the public pre-submission projection of this event is used on the next one.
                reactive = (actor+1+entry[0])%b.N
            meter.add(key,actor,entry[2:])
        length = i
    check(length==CHECKS[-1])
    for key,team in teams.items():
        for j,stream in enumerate(team):
            code = logs[key][j]
            code[0] = stream.first
            meter.observed[stream.mode] += stream.events
            meter.peak[stream.mode] = max(meter.peak[stream.mode],stream.peak)
            for k,n in enumerate(CHECKS):
                if code[1]&(1<<k):
                    check(0<code[0]<=n)
    return logs


def simulate(seed,category,index,table,meter):
    specs = panel.cohort(seed,category,index)
    record = {key:{mode:[] for mode in b.MODES} for key in SOURCES}
    for slot,rate,size in specs:
        worlds = source(seed,category,index,slot,"tasks")
        actors = source(seed,category,index,slot,"teachers")
        sequence = (table[panel.draw(worlds,rate,size)] for _ in range(CHECKS[-1]))
        logs = play(sequence,actors,meter)
        for key,rows in logs.items():
            for mode,summary in zip(b.MODES,rows,strict=True):
                record[key][mode].append(summary)
    return dict(source=b.o.p.n.root(specs),choices=record)
