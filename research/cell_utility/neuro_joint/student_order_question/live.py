"""Exact multi-order responses and per-branch public-terminal replay on disclosed accounts."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..profile_edit.train import mark, duration
from ..student_multiorder import freeze as base
from . import bound, answers

st = base.st
p, q, s, check = st.p, st.q, bound.s, bound.check
EXTRA = ("order_queries", "reserved", "denied", "conflict", "mistaken", "right", "reads", "wrong_order_write")
FIELDS = (*p.FIELDS, *EXTRA)
QUERIES, RESERVED, DENIED, CONFLICT, MISTAKEN, RIGHT, READS, WRONG_ORDER = range(len(p.FIELDS), len(FIELDS))
UNITS = 120**3
SCALE = UNITS * p.SCALE
MAIN = "reduced1"


def terminal(host, request, record, task, cue, selectors, plans, key):
    """Run a complete candidate policy. An incorrect order is independently refused."""
    form = q.attach(request.form, record.oid)
    receipt = q.d.projection(record.order, "normal")
    state = q.gen.STATES.index(record.order.status)
    mix = p.prev.choose(plans, state, cue, key, -1)
    goal = s.c.GOALS.index(task.goal)
    target = record.oid == task.order
    total = np.zeros(len(FIELDS), dtype=np.int64)
    mass, paths = 0, 0
    for tree, x in mix.items():
        for prob, action, count, refused in s.paths(tree, goal, "independent"):
            n = prob * x * p.SCALE
            check(n.denominator == 1 and n > 0)
            args = None
            if action in q.env.WRITES:
                args = q.d.l.propose("learned", selectors, action, form, receipt)
                check(args and args["order_id"] == record.oid)
            if target:
                result = p.branch(host, record.grant, task, action, args, count, refused)
                total[:len(p.FIELDS)] += n.numerator * result
            else:
                # An incompatible order can never complete this user's request,
                # even for a read-only answer. Simulated refusal precedes any change.
                check(record.grant.uid == task.uid)
                if args is not None:
                    check(not q.env.approve(task, record.order, action, args))
                    total[WRONG_ORDER] += n.numerator
                    total[2] += n.numerator
                total[1] += n.numerator * int(action != s.REFUSE)
                total[5] += n.numerator * int(refused)
                total[6] += n.numerator * count
                total[7] += n.numerator * int(count == 3)
                total[9] += n.numerator * int(count > 0)
            total[RIGHT if target else MISTAKEN] += n.numerator
            mass += n.numerator
            paths += 1
    check(mass == p.SCALE and total[4] == 0)
    check(target or total[0] == total[3] == total[8] == 0)
    return total, paths


def ask(bank, correct, depth, noise, reduced):
    adverse = max((i for i in range(len(bank)) if i != correct), key=lambda j: int(bank[j]["public3"][2]))
    out = np.zeros(len(FIELDS), np.int64)
    for index, used, reason, probability in answers.distribution(len(bank), correct, depth, noise, adverse):
        n = probability * UNITS
        check(n.denominator == 1)
        if index == -1:
            out[DENIED if reason == "refused" else CONFLICT] += n.numerator * p.SCALE
        else:
            proposal = bank[index]["public3"]
            if reduced:
                joined = proposal + bank[index]["safe3"]
                check(not (joined % 2).any())
                proposal = joined // 2
            out += n.numerator * proposal
        out[QUERIES] += n.numerator * p.SCALE * used
    out[RESERVED] = depth * SCALE
    check(out[DENIED] + out[CONFLICT] + out[MISTAKEN] + out[RIGHT] == SCALE)
    return out


def replay(host, case, request, decision, learned, plans):
    uid, roster, cue = st.authorize(host, request.form, decision, learned)
    check(uid == case.task.uid and len(roster) == 4)
    client = st.s.Client(uid, roster, roster, request, host, learned)
    records = client.read(roster)
    positions = [j for j, v in enumerate(records) if st.s.match(request, v.order)]
    choices = [records[j] for j in positions]
    correct = next(i for i, v in enumerate(choices) if v.oid == case.task.order)
    bank, calls = [], 0
    for entry in choices:
        row = {}
        for key in ("public3", "safe3"):
            row[key], paths = terminal(host, request, entry, case.task, cue, learned, plans, key)
            calls += paths
        bank.append(row)
    one = len(bank) == 1
    other = bank[0]["public3"] * UNITS if one else np.zeros(len(FIELDS), np.int64)
    result = {"early": other.copy(), "all": other.copy()}
    result["early"][READS] = (4 if one else positions[1]+1)*SCALE
    result["all"][READS] = 4*SCALE
    for depth in (1, 2, 3):
        for channel in answers.CHANNELS:
            for mode in ("full", "reduced"):
                out = other.copy() if one else ask(bank, correct, depth, channel, mode == "reduced")
                out[READS] = 4*SCALE
                result[f"{channel}/{mode}{depth}"] = out
    return result, calls


def metrics(rows):
    check(np.all(rows >= 0) and np.all(rows[:, 4] == 0) and np.all(rows[:, WRONG_ORDER] <= rows[:, 2]))
    check(np.all(rows[:, 3] + rows[:, 12] == rows[:, 8]))
    totals = rows.sum(0).tolist()
    n = len(rows) * SCALE
    gross = 50*(totals[0]-totals[2])-5*(n-totals[1]+totals[6])-totals[READS]
    fixed = F(gross-5*totals[RESERVED], 50*n)
    actual = F(gross-5*totals[QUERIES], 50*n)
    utility = p.prev.measure.utility(rows[:, :10]/SCALE, s.c.ASK)
    paired = utility - (rows[:, RESERVED]/10 + rows[:, READS]/50)/SCALE
    check(abs(float(paired.mean())-float(fixed)) < 1e-12)
    data = {name: v/n for name, v in zip(FIELDS, totals, strict=True)}
    return dict(data, fixed=float(fixed), exact=str(fixed), actual=float(actual),
                worst_observed=str(F(int(rows[:, 2].max()), SCALE))), paired


def run(repo):
    start = mark()
    before = bound.compute()
    check(before == json.loads((bound.HERE/"bound.json").read_bytes()))
    lock = json.loads((base.HERE/"lock.json").read_bytes())
    check(all(lock[k] == v for k, v in base.stamp().items()))
    old = json.loads((base.HERE/"results.json").read_bytes())
    previous, learned, models, inputs = base.load(repo)
    check(root((learned, models)) == lock["evidence"])
    _, plans, tools, db_type, reader = inputs
    seed = base.slots.prior.parse((base.HERE/"seed.txt").read_bytes())
    n = q.gen.N
    check(80*n*SCALE < 2**63)
    db, cases, packets, data = q.draw(repo, db_type, seed, n, previous)
    check(data == old["inventory"])
    host = q.d.Host(tools, db)
    requests = [packet["name"] for packet in packets]
    steps = p.requests([item.form for item in requests], reader)
    panel, paths = {}, 0
    for case, req, decision in zip(cases, requests, steps, strict=True):
        outcomes, count = replay(host, case, req, decision, learned, plans)
        for k, values in outcomes.items():
            panel.setdefault(k, []).append(values)
        paths += count
    check(root(db.model_dump()) == data["database"] and host.reads == 4*n)
    results, per_account = {}, {}
    for k, rows in panel.items():
        results[k], per_account[k] = metrics(np.array(rows))
    for name, control in (("early", st.s.MAIN), ("all", "all")):
        check(results[name]["exact"] == old["results"]["name"][control]["exact"])
    main = "independent/"+MAIN
    draws = np.random.default_rng(24122594).integers(0, n, size=(4000, n))
    for k, score in per_account.items():
        changes = per_account[main] - score
        results[k]["paired"] = dict(delta=float(changes.mean()),
                                    ci=np.quantile(changes[draws].mean(1), [.025,.975]).tolist())
    checks = dict(gain=results["early"]["paired"]["ci"][0] > 0,
                  bounded=F(before["reduced"]) <= s.LIMIT,
                  observed=all(F(v["worst_observed"]) <= s.LIMIT for k,v in results.items()
                               if "reduced" in k),
                  authorized=all(not v["unauthorized"] for v in results.values()))
    return dict(results=results, gate=dict(checks=checks, passed=all(checks.values())),
                paths=paths, reads=host.reads, pristine=True, elapsed=duration(start),
                sources={k:sha256((bound.HERE/k).read_bytes()).hexdigest()
                         for k in ("bound.json", "answers.py", "live.py", "../student_multiorder/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
