"""On-policy multi-order calls with an independently checked terminal action."""
from collections import Counter
from fractions import Fraction as F

import numpy as np

from prefix import root
from ..profile_edit.train import mark, duration
from . import search as s

q, p, env, l, check = s.q, s.p, s.env, s.l, s.check
PRICE = F(1, 50)


def authorize(host, form, decision, learned):
    a, b, bits = decision
    if a != form.primary or b != env.LOOK:
        return None
    args = l.propose("learned", learned, a, form)
    if args is None:
        return None
    uid = host.lookup(a, args, False)
    if uid is None:
        return None
    # The synthetic device releases this roster after a successful unique lookup.
    roster = tuple(host.db.users[uid].orders)
    check(len(roster) == len(set(roster)) == 4)
    check(sum(bits) <= 1)
    return uid, roster, bits.index(1) if any(bits) else -1


def act(host, case, request, decision, arm, models, learned, plans, trace):
    stats = Counter()
    zero = np.zeros(len(p.FIELDS), np.int64)
    permission = authorize(host, request.form, decision, learned)
    if permission is None:
        return zero, "identity_failed", stats
    uid, roster, cue = permission
    stats["authorized"] = 1
    check(uid == case.task.uid and cue == case.cue)
    allowed = s.scope(request, roster)
    client = s.Client(uid, roster, allowed, request, host, learned)
    reads = host.reads
    record, reason, work = s.locate(client, request, arm, models)
    stats.update(work)
    check(len(client.used) == host.reads - reads == stats["reads"] <= 4)
    stats["outside_reads"] = len(client.used - set(allowed))
    stats["target_seen"] = int(case.task.order in client.used)
    stats["extra"] = len(client.used - {case.task.order})
    if record is None:
        return zero, reason, stats
    # This comparison belongs to the evaluator, after the decision. A scope error is fatal.
    stats["incorrect"] = int(record.oid != case.task.order)
    check(not stats["incorrect"] and reason == "identified")
    selected = q.attach(request.form, record.oid)
    state = q.gen.STATES.index(record.order.status)
    active = record.grant, state, cue, q.d.projection(record.order, "normal")
    out = p.terminal(host, case.task, selected, learned, "learned", active, plans, trace)
    check(out[4] == 0)
    return out, reason, stats


def apply(host, cases, packets, steps, arm, kind, models, learned, plans):
    n = len(cases)
    rows = np.zeros((n, len(p.FIELDS)), np.int64)
    trace, stops, totals = p.Trace(), Counter(), Counter()
    reads = np.zeros(n, np.int64)
    for i, case in enumerate(cases):
        result, reason, stats = act(host, case, packets[i][kind], steps[i], arm, models, learned, plans, trace)
        stops[reason] += 1
        totals.update(stats)
        reads[i] = stats["reads"]
        rows[i] = result
    summary = p.metrics(rows)
    value = F(summary["exact"]) - PRICE * F(totals["reads"], n)
    score = p.prev.measure.utility(rows[:, :10]/p.SCALE, p.prev.s.c.ASK) - float(PRICE)*reads
    check(abs(float(score.mean()) - float(value)) < 1e-12)
    audit = dict(terminal=summary, score=float(value), exact=str(value), stops=dict(stops), totals=dict(totals),
                 mean_reads=float(reads.mean()), located=stops["identified"]/n, trace=trace.result(),
                 account_outcomes=root([reads.tolist(), rows.tolist()]))
    return audit, (score, rows[:, 0]/p.SCALE, reads)


def paired(groups, n):
    draws = np.random.default_rng(24122594).integers(0, n, size=(4000, n))
    means = {}
    result = {}
    for arm in s.ARMS:
        # The two reference types share an account, intention, consent and order.
        means[arm] = np.mean([groups[kind][arm] for kind in ("order", "variant")], axis=0)
    for arm, row in means.items():
        delta = means[s.MAIN] - row
        bounds = np.quantile(delta[0][draws].mean(1), [.025, .975]).tolist()
        result[arm] = dict(score=float(row[0].mean()), completion=float(row[1].mean()),
                           reads=float(row[2].mean()), score_gain=float(delta[0].mean()),
                           completion_gain=float(delta[1].mean()), reads_saved=float(-delta[2].mean()),
                           ci=bounds)
    return result


def gate(report, pairs, n):
    control = pairs["all"]
    stats = [item for group in report.values() for item in group.values()]
    checks = dict(scope=all(x["totals"].get("outside_reads", 0) == 0 for x in stats),
                  target=all(x["totals"].get("incorrect", 0) == 0 for x in stats),
                  consent=all(x["terminal"]["unauthorized"] == 0 for x in stats),
                  outside=all(item["totals"].get("reads", 0) == 0 for item in report["outside"].values()),
                  identified=all(report[k][s.MAIN]["stops"].get("identified", 0) == n
                                 for k in ("order", "variant")),
                  preserved=control["completion_gain"] >= 0, cheaper=control["reads_saved"] > 0,
                  better=control["ci"][0] > 0)
    return dict(checks=checks, passed=all(checks.values()))


def execute(repo, seed, n, inputs):
    previous, selectors, models, envs = inputs
    lock, trees, tools, db_type, reader = envs
    proof = p.prev.risk_bounds(trees, lock)[p.prev.MAIN]
    start = mark()
    db, cases, packets, inventory = q.draw(repo, db_type, seed, n, previous)
    forms = [g["order"].form for g in packets]
    check(all(all(v.form == forms[i] for v in packet.values()) for i, packet in enumerate(packets)))
    steps = p.requests(forms, reader)
    host = q.d.Host(tools, db)
    setup = duration(start)
    results, groups = {}, {}
    for kind in q.KINDS:
        outcomes, records = {}, {}
        for arm in s.ARMS:
            begin = mark()
            item, rows = apply(host, cases, packets, steps, arm, kind, models, selectors, trees)
            item["cost"] = duration(begin)
            outcomes[arm], records[arm] = item, rows
        check(root(db.model_dump()) == inventory["database"])
        results[kind], groups[kind] = outcomes, records
    pairs = paired(groups, n)
    check(host.reads == sum(item["totals"].get("reads", 0) for g in results.values() for item in g.values()))
    return dict(results=results, paired=pairs, inventory=inventory, setup=setup, pristine=True,
                gate=gate(results, pairs, n), identity_tool_calls=host.calls, read_tool_calls=host.reads,
                proposal_bound=proof)
