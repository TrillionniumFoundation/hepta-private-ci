"""Regenerate the authorized training pool and freeze every exactly matched cohort."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from prefix import DOMAINS,root
from ..student_teacher_crossturn import match as old
from . import policy as p

h = old.h
HOME = Path(__file__).parent
FILES = ("PLAN.md","policy.py","train.py","test_policy.py")


def align(air,retail):
    demand = old.batches(air)
    sizes = old.frequency(air)
    h.check(sizes==[7,8,9] and demand=={0:9,1:9,2:5,3:1})
    owners = sorted({x[2] for x in retail},key=lambda u:root(["post-turn-owner",u]))
    chosen = []
    for group in combinations(owners,3):
        panel = old.select(retail,demand,set(group))
        if panel and old.frequency(panel)==sizes:
            h.check(len(panel)==24 and old.batches(panel)==demand)
            chosen.append(panel)
    h.check(len(chosen)==13)
    return chosen


def run(repo):
    tick = h.now()
    base = (h.HERE/"matched.json").read_bytes()
    old_tables = json.loads(base)
    for path,digest in old_tables["sources"].items():
        h.check(sha256((h.HERE/path).read_bytes()).hexdigest()==digest)
    old_model = json.loads((h.HERE/"models.json").read_bytes())
    eligible = {}
    for d in DOMAINS:
        records,meter = h.replay(repo,d,True,lambda x:None)
        examples = old.train.paired(records,d,meter)
        baseline = old.train.fit(examples,24,meter)
        h.check(meter==old_model["accounts"][d])
        h.check(json.loads(json.dumps(baseline))==old_model["tables"][d])
        eligible[d] = examples
    before = h.now()
    air = eligible["airline"][:24]
    panels = align(air,eligible["retail"])
    assignments = {"airline-00":air,**{"retail-%02d"%i:rows for i,rows in enumerate(panels)}}
    sources = old_tables["variants"]["by_ordinal_and_owners"]["tables"]
    tables,counts = {},{}
    for name,lessons in assignments.items():
        tables[name] = p.parts([triple for _,_,_,triple in lessons])
        sums = p.rebuild(tables[name])
        if name.endswith("-00"):
            original = sources[name.split("-")[0]]
            for t in range(3):
                h.check(list(sums[p.SINGLE[t]])==original["single"][t])
                h.check(list(sums[p.CYCLE[t]])==original["mixed"][t]["central"])
        positive = [sum(row[2::3]) for row in sums.values()]
        counts[name] = dict(operations_histogram=dict(Counter(positive)),
                            active_buckets=[sum(bool(sum(row[i:i+3])) for i in range(0,90,3))
                                            for row in sums.values()])
    output = dict(base=sha256(base).hexdigest(),tables=tables,counts=counts,
                  programs={k:sha256((HOME/k).read_bytes()).hexdigest() for k in FILES},
                  panel_totals=dict(cohorts=14,assignments=27,labels_each=24,
                     packed_per_assignment=3*p.cell.WIRE.size,
                     stored_total_bytes=14*9*p.cell.WIRE.size))
    return output,dict(activation=h.elapsed(before),total=h.elapsed(tick))


if __name__=="__main__":
    h.check(len(sys.argv)==3)
    record,timing = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as file:
        print(json.dumps(timing,sort_keys=True,indent=2),file=file)
    print(json.dumps(record,sort_keys=True,indent=2))
