"""Feedback-only fit and exact finite certificates for private tree mixtures."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from prefix import root
from ..student_leaf import train as prior
from . import solver as opt

s, check = opt.s, opt.check
HERE = Path(__file__).parent
FILES = ("PLAN.md", "solver.py", "train.py", "../student_leaf/train.py",
         "../student_leaf/lock.json", "../student_leaf/solver.py", "../student_leaf/live.py")
KEYS = ("safe3", "open3", "joint3", "simple3", "mix1", "mix2", "mix3")
MAIN = "mix3"


def sparse(seq):
    return [[k, str(v)] for k, v in enumerate(seq) if v]


def dense(seq, size, cast):
    out = [cast(0)] * size
    for k, v in seq:
        check(0 <= k < size and out[k] == 0 and cast(v) != 0)
        out[k] = cast(v)
    return out


def decode(node, d, labels):
    if type(node) is int:
        check(node in (s.REFUSE, *labels))
        return s.Node(node)
    check(d > 0 and len(node) == 3)
    return s.question(node[0], *[decode(c, d - 1, labels) for c in node[1:]])


def restore(policy, labels, d):
    mix = {decode(node, d, labels): F(x) for node, x in policy["trees"]}
    check(len(mix) == len(policy["trees"]) and min(mix.values()) > 0 and sum(mix.values()) == 1)
    return mix


def exposure(w, d, bank, generate):
    key = root([d, [str(x) for x in w]])
    if generate and key not in bank:
        _, _, q, prices = opt.worst(d, tuple(w))
        bank[key] = [sparse(q), sparse(prices)]
    witness, majorant = bank[key]
    return opt.verify_risk(d, w, dense(witness, 3**d, F), dense(majorant, 1 + 2*d, F))


def evidence(labels, weights, d, mix, bank, generate=False):
    value = sum(x * opt.utility(t, labels, weights) for t, x in mix.items())
    risk, revealed = [], []
    for g in opt.GOALS:
        w = opt.mixture_risk(mix, labels, d, g)
        a, b = exposure(w, d, bank, generate)
        # The two expectations are compared before any averaging over user intent.
        lo = hi = F(0)
        for tree, x in mix.items():
            i, j = exposure(opt.risks(tree, labels, d)[g], d, bank, generate)
            lo += x * i
            hi += x * j
        check(a <= hi)
        risk.append([str(a), str(b)])
        revealed.append([str(lo), str(hi)])
    return dict(trees=[[t.code(), str(x)] for t, x in mix.items()], value=str(value),
                risk=risk, revealed=revealed)


def fit(labels, weights, joint, bank):
    plans = {"joint3": {joint: F(1)}}
    certificates = {}
    for d in (1, 2, 3):
        pricing = opt.Price(labels, weights, d)
        mix, prices, columns, safe, unconstrained = opt.solve(pricing)
        key = "mix" + str(d)
        plans[key] = mix
        upper, _ = pricing.upper(prices)
        certificates[key] = dict(prices=sparse(prices), upper=str(upper), columns=columns)
    plans["safe3"] = {safe: F(1)}
    plans["open3"] = {unconstrained: F(1)}
    plans["simple3"] = opt.trim(plans["open3"], labels, 3, safe)
    policies = {k: evidence(labels, weights, int(k[-1]), plans[k], bank, True) for k in KEYS}
    return dict(labels=list(labels), weights=list(weights), policies=policies, certificates=certificates)


def audit(record):
    """Consumes the saved witnesses and integer prices only. No linear optimizer."""
    plans, gaps = {}, {}
    for idx, row in record["contexts"].items():
        labels, weights = tuple(row["labels"]), tuple(row["weights"])
        ctx = tuple(map(int, idx.split(",")))
        check(weights == tuple(3 if i == ctx[1] else 1 for i in opt.GOALS))
        check(not all(y in s.c.env.WRITES for y in labels))
        plans[ctx] = {}
        for key in KEYS:
            d = int(key[-1])
            info = row["policies"][key]
            mix = restore(info, labels, d)
            check(evidence(labels, weights, d, mix, record["bank"]) == info)
            if key not in ("joint3", "open3"):
                check(max(F(hi) for _, hi in info["risk"]) <= s.LIMIT)
            if key.startswith("mix"):
                cert = row["certificates"][key]
                pricing = opt.Price(labels, weights, d)
                upper, _ = pricing.upper(dense(cert["prices"], pricing.width, int))
                gap = upper - F(info["value"])
                check(upper == F(cert["upper"]) and gap >= 0)
                gaps[ctx, d] = gap
            if key == "safe3":
                pricing = opt.Price(labels, weights, d)
                value, safe = pricing.maximize([0] * pricing.width, no_write=True)
                check(F(info["value"]) == value and mix == {safe: F(1)})
            plans[ctx][key] = mix
    check(len(gaps) == 48 and set(plans) == {(i, j) for i in range(4) for j in range(4)})
    return plans, dict(count=len(gaps), exact=gaps_count(gaps), max_gap=str(max(gaps.values())))


def gaps_count(gaps):
    return sum(gap == 0 for gap in gaps.values())


def sources():
    return {name: sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def feedback(repo):
    lock, (tools, db, groups, reader, trees) = prior.build(repo)
    check(lock == json.loads((prior.HERE/"lock.json").read_bytes()))
    before = root(db.model_dump())
    owner, _ = prior.prior.e.count_rows(tools, db, groups["feedback"], "feedback")
    training = owner.sum(axis=(0, 3))
    check(root(training.tolist()) == lock["training"] and root(db.model_dump()) == before)
    data = {}
    for state, cue in sorted(trees):
        matrix = training[state, cue]
        labels = tuple(matrix.argmax(axis=1).tolist())
        weights = matrix.sum(axis=1).tolist()
        check(weights == [min(weights) * (3 if i == cue else 1) for i in opt.GOALS])
        data[f"{state},{cue}"] = (labels, tuple(x // min(weights) for x in weights),
                                  trees[state, cue]["joint3"])
    return data, (tools, db, groups, reader)


def build(repo):
    data, _ = feedback(repo)
    bank = {}
    contexts = {key: fit(*args, bank) for key, args in data.items()}
    lock = dict(bank=bank, contexts=contexts, sources=sources())
    _, lock["accuracy"] = audit(lock)
    return lock


def load(repo):
    data, env = feedback(repo)
    lock = json.loads((HERE/"lock.json").read_bytes())
    check(lock["sources"] == sources() and set(lock["contexts"]) == set(data))
    for idx, (labels, weights, joint) in data.items():
        row = lock["contexts"][idx]
        check((labels, weights) == (tuple(row["labels"]), tuple(row["weights"])))
        check(restore(row["policies"]["joint3"], labels, 3) == {joint: F(1)})
    plans, accuracy = audit(lock)
    check(lock["accuracy"] == accuracy)
    return lock, plans, env


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1])), sort_keys=True, separators=(",", ":")))
