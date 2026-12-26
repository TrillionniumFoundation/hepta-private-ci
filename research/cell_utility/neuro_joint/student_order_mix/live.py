"""Replay the frozen menu on actual read receipts. Use exact weights for all rates."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_order_question import live as a
from . import solver as m, train

check, st, p, q = m.check, a.st, a.p, a.q
CHANNELS = ("independent", "worst_option")


def blend(bank, x):
    return tuple((x*int(y)+(1-x)*int(z))/p.SCALE
                 for y,z in zip(bank["public3"], bank["safe3"], strict=True))


def answer(rows, target, channel):
    """The respondent alone sees the target. Pressure sends mistakes to the riskiest item."""
    out = list(rows[0])
    if len(rows) > 1:
        others = [row for i,row in enumerate(rows) if i != target]
        check(channel in CHANNELS)
        if channel == "worst_option":
            others = [max(others, key=lambda z:z[2])]
        out = [m.P*y + m.E*sum(z)/len(z) for y,z in zip(rows[target], zip(*others), strict=True)]
        out[a.QUERIES] = out[a.RESERVED] = F(1)
        out[a.DENIED] = m.R
    out[a.READS] = F(4)
    check(out[a.RIGHT]+out[a.MISTAKEN]+out[a.DENIED] == 1)
    check(out[3] + out[12] == out[8] and out[4] == 0)
    check(out[a.WRONG_ORDER] <= out[2] and all(z >= 0 for z in out))
    return tuple(out)


def replay(host, case, req, decision, learned, plans, records):
    uid, roster, cue = st.authorize(host, req.form, decision, learned)
    reader = st.s.Client(uid, roster, roster, req, host, learned)
    choices = [z for z in reader.read(roster) if st.s.match(req, z.order)]
    statuses = [min(2, q.gen.STATES.index(z.order.status)) for z in choices]
    counts = tuple(statuses.count(j) for j in range(3))
    if len(choices) > 1:
        rates = m.route(counts, cue, records)
        context = m.code(counts, cue)
    else:
        rates = {k:(F(1),)*3 for k in m.ARMS}
        context = None
    # The next block is the evaluator. Only the visible state above determines the menu.
    check(uid == case.task.uid and len(roster) == 4)
    target = next(i for i,z in enumerate(choices) if z.oid == case.task.order)
    bank, paths = [], 0
    for z in choices:
        row = {}
        for key in ("public3", "safe3"):
            row[key], count = a.terminal(host, req, z, case.task, cue, learned, plans, key)
            paths += count
        bank.append(row)
    result = {}
    for arm, x in rates.items():
        outcomes = [blend(row, x[status]) for row,status in zip(bank, statuses, strict=True)]
        for channel in CHANNELS:
            record = answer(outcomes, target, channel)
            bound = (m.s.LIMIT if context is None else F(records[context]["worst"][arm]))
            check(record[2] <= bound)
            result[f"{channel}/{arm}"] = record
    return result, paths, context


def summarize(rows):
    means = {name:float(sum(z)/len(rows)) for name,z in zip(a.FIELDS, zip(*rows), strict=True)}
    scores = [z[0]-z[2]-(1-z[1]+z[6]+z[a.RESERVED])/10-z[a.READS]/50 for z in rows]
    exact = sum(scores)/len(rows)
    report = dict(means, exact=str(exact), net=float(exact), worst_observed=str(max(z[2] for z in rows)))
    return report, scores


def run(repo):
    start = a.mark()
    lock = train.build(json.loads((train.HERE/"lock.json").read_bytes()))
    benchmark = json.loads((m.b.HERE/"results.json").read_bytes())
    frozen = json.loads((a.base.HERE/"lock.json").read_bytes())
    check(all(frozen[k] == v for k,v in a.base.stamp().items()))
    data = json.loads((a.base.HERE/"results.json").read_bytes())
    previous, learned, models, inputs = a.base.load(repo)
    check(root((learned, models)) == frozen["evidence"])
    _, plans, tools, db_type, reader = inputs
    seed = a.base.slots.prior.parse((a.base.HERE/"seed.txt").read_bytes())
    n = q.gen.N
    db, cases, packets, inventory = q.draw(repo, db_type, seed, n, previous)
    check(inventory == data["inventory"])
    host = q.d.Host(tools, db)
    requests = [item["name"] for item in packets]
    steps = p.requests([req.form for req in requests], reader)
    panel, paths, context_counts = {}, 0, Counter()
    for case, req, decision in zip(cases, requests, steps, strict=True):
        records, count, context = replay(host, case, req, decision, learned, plans, lock["certificates"])
        if context is not None:
            context_counts[context] += 1
        for key,row in records.items():
            panel.setdefault(key, []).append(row)
        paths += count
    check(sum(context_counts.values()) == inventory["duplicate_names"])
    check(paths == benchmark["paths"] and host.reads == 4*n)
    check(root(db.model_dump()) == inventory["database"])
    results, paired = {}, {}
    for k, rows in panel.items():
        results[k], paired[k] = summarize(rows)
    draws = np.random.default_rng(24122595).integers(0, n, size=(4000, n))
    for channel in CHANNELS:
        for name, old in (("half", "reduced1"), ("full", "full1")):
            expected = benchmark["results"][f"{channel}/{old}"]
            result = results[f"{channel}/{name}"]
            check(all(result[k] == expected[k] for k in ("exact", "worst_observed", *a.FIELDS)))
        main = paired[f"{channel}/classes"]
        for arm in m.ARMS:
            key = f"{channel}/{arm}"
            changes = [u-v for u,v in zip(main, paired[key], strict=True)]
            avg = sum(changes)/len(changes)
            ci = np.quantile(np.array(changes, float)[draws].mean(1), [.025,.975])
            results[key]["paired"] = dict(delta=float(avg), exact=str(avg), ci=ci.tolist(),
                                          wins=sum(x>0 for x in changes), losses=sum(x<0 for x in changes))
    checks = dict(gain=results["independent/half"]["paired"]["ci"][0] > 0,
                  bounded=F(lock["comparison"]["classes"]["worst"]) <= m.s.LIMIT,
                  observed=all(F(row["worst_observed"]) <= m.s.LIMIT for k,row in results.items()
                               if not k.endswith("/full")),
                  authorized=all(row["unauthorized"] == 0 for row in results.values()))
    return dict(results=results, gate=dict(checks=checks, passed=all(checks.values())),
                paths=paths, reads=host.reads, contexts=dict(context_counts),
                elapsed=a.duration(start), pristine=True,
                sources={k:sha256((train.HERE/k).read_bytes()).hexdigest()
                         for k in ("lock.json", "live.py", "../student_multiorder/results.json")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
