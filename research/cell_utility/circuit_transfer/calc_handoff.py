"""Student handoff in separate feedback worlds. The evaluator runs after all eight decisions."""
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
import json
import os
from pathlib import Path
import sys

import calc_program as p
import calc_stream as s

check = p.check
LIMITS = (F(0),F(1,4),F(1,3),F(1,2),F(3,4),F(1))
ARMS = ("local","shared","human","combined")
OFFSETS = tuple(range(4))
PRIMARY = F(1,2)


def rankings(features,manual):
    # Only public question text and the old human library enter the rankings.
    groups = {}
    result = []
    for j,f in enumerate(features):
        offer = manual.bid(f)
        human = (F(offer[0],offer[1]),offer[2]) if offer else None
        prior = []
        group = groups.setdefault(len(f.values),[])
        for k in group:
            if 8*k//len(features)==8*j//len(features):
                continue
            a = features[k].terms
            n = len(a & f.terms)
            if n:
                prior.append((F(n,len(a)+len(f.terms)-n),k))
        group.append(j)
        result.append((human,sorted(prior,key=lambda row:(-row[0],row[1]))))
    return result


@dataclass
class State:
    offset: int
    arm: str
    cutoff: F
    shadow: bool
    learned: dict = field(default_factory=dict)
    seen: set = field(default_factory=set)
    offered: list = field(default_factory=list)

    def select(self,j,ranking):
        human,ordered = ranking
        match = human if self.arm in ("human","combined") else None
        if self.arm!="human":
            for score,k in ordered:
                if score<self.cutoff or (match and score<=match[0]):
                    break
                if k in self.learned and (self.arm!="local" or k%4==j%4):
                    match = (score,self.learned[k])
                    break
        return match[1] if match and match[0]>=self.cutoff else None

    def commit(self,j,ranking,run):
        check(j==len(self.offered))
        record = self.select(j,ranking)
        if record is None:
            decision = [None,0,None]
        else:
            check(record.index<0 or record.index in self.seen)
            _,_,_,calls,end = run(j,record)
            decision = [record.index,calls,end]
        self.offered.append(decision)
        return decision

    def feedback(self,j,oracle):
        if self.shadow or self.offered[j][-1] is None:
            check(j not in self.seen)
            self.seen.add(j)
            item = oracle(j,(j+self.offset)%4)
            if item is not None:
                check(item.index==j and item.owner==j%4)
                self.learned[j] = item

    def verify_reads(self,n):
        allowed = {j for j in range(n) if self.shadow or self.offered[j][-1] is None}
        check(self.seen==allowed and self.learned.keys()<=allowed,"feedback")
        for j,(k,calls,end) in enumerate(self.offered):
            if k is not None and k>=0:
                check(k in self.learned and 8*k//n<8*j//n,"time")
                check(self.arm!="local" or j%4==k%4)
            if k is None:
                check(calls==0 and end is None)


def forecast(features,ranks,oracle,seal):
    worlds = [State(*k) for k in product(OFFSETS,ARMS,LIMITS,(False,True))]
    n = len(features)
    for b in range(8):
        ids = [j for j in range(n) if j*8//n==b]
        @lru_cache(None)
        def run(j,item):
            return s.predict(item,features[j].values)
        records = [[j,[state.commit(j,ranks[j],run) for state in worlds]] for j in ids]
        digest = p.digest(records)
        seal(b,records)
        check(digest==p.digest(records),"seal")
        for j in ids:
            for state in worlds:
                state.feedback(j,oracle)
        run.cache_clear()
    for state in worlds:
        state.verify_reads(n)
    return worlds


def classify(data):
    # Official markers can differ from strict rational parsing. Count both.
    answers,labels,problems = [],[],Counter()
    for j,line in enumerate(data["test"][1:]):
        row = json.loads(line)
        demo = json.loads(data["example_model_solutions"][j+1])
        check(row["question"]==demo["question"])
        answer = p.final(row["answer"])
        answers.append(str(answer))
        hits = []
        for source in p.TEACHERS:
            ok = demo[source]["is_correct"]
            check(type(ok) is bool)
            hits.append(ok)
            try:
                _,marker,end = demo[source]["solution"].rpartition("A:")
                check(marker)
                correct = (p.scalar(end)==answer)
            except ValueError:
                problems["unparsed"] += 1
                problems["unparsed_true"] += int(ok)
            else:
                problems["parsed"] += 1
                problems["differences"] += int(correct!=ok)
        labels.append(hits)
    return answers,labels,problems


def score(world,answers,labels):
    done = [j for j,(_,_,end) in enumerate(world.offered) if end is not None]
    wins = losses = good = any_harm = 0
    buyers = [0]*4
    for j in done:
        student = int(answers[j]==world.offered[j][2])
        teacher = int(labels[j][(j+world.offset)%4])
        good += student
        wins += int(student and not teacher)
        losses += int(teacher and not student)
        any_harm += int(not student and any(labels[j]))
        buyers[j%4] += student-teacher
    check(wins-losses==sum(buyers))
    return [len(done),good,wins,losses,any_harm,sum(v[1] for v in world.offered),len(world.learned),buyers]


def evaluate(worlds,answers,labels):
    index = {(w.offset,w.arm,w.cutoff,w.shadow):w for w in worlds}
    base = [sum(row[(j+k)%4] for j,row in enumerate(labels)) for k in OFFSETS]
    results = {}
    for t in LIMITS:
        table = {}
        for arm in ARMS:
            cells = []
            for offset in OFFSETS:
                active,shadow = (index[offset,arm,t,b] for b in (False,True))
                rows = [score(q,answers,labels) for q in (active,shadow)]
                removed = shadow.learned.keys()-active.learned.keys()
                check(removed=={j for j in shadow.learned if active.offered[j][2] is not None})
                changed = sum(u!=v for u,v in zip(active.offered,shadow.offered,strict=True))
                if arm=="human":
                    check(changed==0)
                cells.append([*rows,len(removed),changed])
            table[arm] = cells
        results[str(t)] = table
    first = results[str(PRIMARY)]
    chosen = [r[0] for r in first["combined"]]
    diff = [(v[2]-v[3])-(q[0][2]-q[0][3]) for v,q in zip(chosen,first["human"],strict=True)]
    passed = (min(r[0] for r in chosen)>0 and sum(r[3] for r in chosen)==0 and
              sum(r[2] for r in chosen)>0 and min(diff)>=0 and max(diff)>0)
    return dict(base=base,tables=results,relative=diff,passed=passed)


def report(root,folder=None):
    data = p.data(root)
    features = list(map(p.features,s.queries(data["test"])))
    manual,_ = s.public_training(data["train"])
    ranks = rankings(features,manual)
    seals = []
    if folder is not None:
        folder.mkdir(exist_ok=False,mode=0o700)
    def seal(b,records):
        check(b==len(seals))
        if folder is not None:
            with (folder/("handoff%d.json"%b)).open("xb") as f:
                f.write(p.canonical(records).encode())
                f.flush()
                os.fsync(f.fileno())
        seals.append(p.digest(records))
    @lru_cache(None)
    def oracle(j,teacher):
        check(8*j//s.N<len(seals))
        x = json.loads(data["test"][j+1])
        d = json.loads(data["example_model_solutions"][j+1])
        check(x["question"]==d["question"])
        plan,_ = p.lesson(features[j],d[p.TEACHERS[teacher]]["solution"],p.final(x["answer"]),model=True)
        return None if plan is None else s.unit(j,j%4,features[j],plan)
    worlds = forecast(features,ranks,oracle,seal)
    check(len(seals)==8 and len(worlds)==192)
    answers,labels,parsing = classify(data)
    result = evaluate(worlds,answers,labels)
    orig = json.loads((p.HERE/"calc_stream.json").read_bytes())
    for arm in ARMS:
        z = result["tables"]["0"][arm][0][1]
        check([z[0],z[1],z[5]]==orig["total"][arm][2:5])
    return result|dict(worlds=len(worlds),seals=seals,parsing=parsing,live_calls=0,production=False)


if __name__=="__main__":
    print(p.canonical(report(*map(Path,sys.argv[1:]))))
