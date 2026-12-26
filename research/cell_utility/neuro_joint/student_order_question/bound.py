"""Exact worst mistake rate when a reply points to a different authorized order."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from ..student_coupling import solver as opt, train as private
from ..student_public import train as public

s, check = opt.s, opt.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "bound.py", "../student_public/lock.json", "../student_coupling/lock.json",
         "../student_coupling/solver.py", "../student_leaf/solver.py",
         "../student_multiorder/lock.json", "../student_multiorder/seed.txt")
REDUCE = F(1, 2)
D = 3


def write_capacity(node):
    return node.action in s.c.env.WRITES or any(write_capacity(t) for t in node.children)


def evaluate(mix, labels, goal, correct):
    total, witnesses = F(0), []
    for tree, x in mix.items():
        risk = opt.risks(tree, labels, D)[goal] if correct else tuple(
            int(opt.terminal(tree, goal, seq) in s.c.env.WRITES) for seq in opt.scenarios(D))
        lo, hi, q, prices = opt.worst(D, risk)
        check(lo == hi)
        witnesses.append(dict(tree=tree.code(), weight=str(x), probability=str(lo),
                              coupling=private.sparse(q), dual=private.sparse(prices)))
        total += x*lo
    return total, witnesses


def compute():
    old = json.loads((private.HERE/"lock.json").read_bytes())
    fresh = json.loads((public.HERE/"lock.json").read_bytes())
    capacity = F(0)
    costs, cases = {}, {}
    for state, cue in product(opt.GOALS, repeat=2):
        idx = f"{state},{cue}"
        row = old["contexts"][idx]
        labels = tuple(row["labels"])
        selected = fresh["certificates"][idx]["policy"]
        learned = private.restore(selected, labels, 3)
        safe = private.restore(row["policies"]["safe3"], labels, 3)
        check(not any(write_capacity(t) for t in safe))
        capacity = max(capacity, sum(x for t, x in learned.items() if write_capacity(t)))
        for g in opt.GOALS:
            correct = evaluate(learned, labels, g, True)[0]
            wrong = evaluate(learned, labels, g, False)[0]
            check(correct == F(selected["revealed"][g][1]) and correct <= s.LIMIT)
            check(correct <= wrong <= capacity)
            costs[state, cue, g] = (correct, wrong)
        cases[state, cue] = (learned, labels)
    # At most .85 first answers select the truthful order, and at most .05 another.
    # All repetitions can reuse that first answer. Thus this is tight for d = 1, 2, 3.
    def exposure(context):
        state, other, cue, goal = context
        return s.FIRST[0]*costs[state,cue,goal][0] + s.FIRST[1]*costs[other,cue,goal][1]
    configs = list(product(opt.GOALS, repeat=4))
    top = max(configs, key=exposure)
    a, b, c, g = top
    value = exposure(top)
    coarse = s.FIRST[0]*s.LIMIT + s.FIRST[1]*capacity
    check(len(configs) == 256 and value <= coarse)
    check(value > s.LIMIT and REDUCE * coarse <= s.LIMIT)
    witness = dict(truth=a, other=b, cue=c, intent=g,
                   correct=evaluate(*cases[a,c], g, True)[1],
                   mistaken=evaluate(*cases[b,c], g, False)[1])
    return dict(configurations=len(configs), capacity=str(capacity), coarse=str(coarse),
                exact=str(value), reduced=str(value*REDUCE), largest_share=str(s.LIMIT / value),
                violations=sum(exposure(z) > s.LIMIT for z in configs), witness=witness,
                sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__ == "__main__":
    print(json.dumps(compute(), sort_keys=True, indent=2))
