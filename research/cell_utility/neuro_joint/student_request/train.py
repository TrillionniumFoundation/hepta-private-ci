"""One extra binary split per frozen state, fitted with exact integer weights."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys

from ..student_trigger import train as old
from . import features as f

r, check = f.r, f.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "features.py", "train.py", "../student_trigger/lock.json",
         "../student_trigger/router.py", "../student_trigger/train.py",
         "../student_batches/selector.py", "../../student/search/host.py")
SOURCES = old.SOURCES
ARMS = {"user": f.USER, "tool": f.TOOL, "joint": f.USER + f.TOOL}
RULES = r.batch.RULES


def fit(cases, owners, frozen):
    weight = r.batch.weights(cases, owners)
    scale = lcm(*(v.denominator for v in weight.values()))
    records = defaultdict(list)
    for row in cases:
        coarse, options = r.batch.options(row.context.observed)
        fine = row.context.state(coarse)
        terms = [r.errors(options[name], row.target) for name in RULES]
        n = weight[row.task] * scale
        check(n.denominator == 1)
        values = tuple((n.numerator*net, n.numerator*neg) for net, _, neg in terms)
        records[fine].append((row.task, row.flags, values))
    result = {name: {} for name in ARMS}
    for state, group in records.items():
        gross = [sum(v[j][0] for _, _, v in group) for j in range(len(RULES))]
        old_rule = frozen[state]
        baseline = gross[RULES.index(old_rule)]
        check(baseline == max(gross))
        fits = {}
        for flag in f.USER + f.TOOL:
            sets = [set(), set()]
            score = [[0]*len(RULES), [0]*len(RULES)]
            low_cost = [[0]*len(RULES), [0]*len(RULES)]
            for task, observed, values in group:
                side = int(flag in observed)
                sets[side].add(task)
                for j, (utility, neg) in enumerate(values):
                    score[side][j] += utility
                    low_cost[side][j] += neg
            support = list(map(len, sets))
            if min(support) < 3:
                continue
            choice = [max(range(len(RULES)), key=lambda k: (score[i][k], low_cost[i][k])) for i in (0, 1)]
            gain = sum(score[i][choice[i]] for i in (0, 1)) - baseline
            if 1000*gain >= scale:
                fits[flag] = dict(gain=str(F(gain, scale)), actions=[RULES[j] for j in choice],
                                  support=support, flag=flag, fallback=old_rule)
        for name, allowed in ARMS.items():
            candidates = [fits[k] for k in allowed if k in fits]
            if candidates:
                result[name][state] = max(candidates, key=lambda x: F(x["gain"]))
    return result


def policy(context, flags, baseline, splits):
    coarse, options = r.batch.options(context.observed)
    rule = splits.get(context.state(coarse))
    if rule is None:
        return r.decide(context, baseline)
    branch = int(rule["flag"] in flags)
    return options[rule["actions"][branch]]


def build(episodes, owners):
    lock = old.fit(episodes, owners)
    check(lock == json.loads((old.HERE/"lock.json").read_bytes()))
    updates = {}
    for j, name in enumerate(SOURCES):
        data = f.cases(episodes[name], owners, True)
        check(r.inventory(data) == lock["support"][name])
        baseline = lock["models"][str(1 << j)]["primary"]
        updates[name] = fit(data, owners, baseline)
    evidence = dict(sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}, splits=updates)
    return evidence, lock


if __name__ == "__main__":
    _, _, episodes, training, _ = r.host.load(Path(sys.argv[1]))
    print(json.dumps(build(episodes, training)[0], sort_keys=True, indent=2))
