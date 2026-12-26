"""The actor only submits field-bound arguments. All checks on the task are in the host."""
from collections import Counter
from hashlib import sha256
from fractions import Fraction as F

import numpy as np

from prefix import encoded
from ..student_fresh import study as prev
from ..student_memory import policy as memory
from . import device as d

l, env, check = d.l, d.env, d.check
FIELDS = (*prev.FIELDS, "blocked", "missing_write", "declined_confirmation", "bad_arguments")
SCALE = 20**3 * 40


class Trace:
    def __init__(self):
        self.digest = sha256()
        self.calls = Counter()
        self.stops = Counter()
        self.paths = 0

    def add(self, action, args):
        self.calls[env.LABELS[action]] += 1
        self.digest.update(encoded((action, args)) + b"\n")

    def result(self):
        return dict(calls=dict(self.calls), stops=dict(self.stops),
                    paths=self.paths, parameters=self.digest.hexdigest())


def requests(forms, reader):
    # The stage-1 visible state contains no identity lookup result except arrival.
    # Batch computing that action has no tool effect. A blocked request stops at once.
    paths = [()] * len(forms)
    outputs = []
    for stage in (0, 1):
        views = [env.View(stage, f.text, f.primary == env.EMAIL, f.primary == env.ZIP, "") for f in forms]
        paths = [p + (memory.observe(obs, "handoff"),) for p, obs in zip(paths, views, strict=True)]
        acts, _ = reader.next(paths, stage)
        outputs.append(acts)
    return [(a, b, path[0][9:13]) for a, b, path in zip(*outputs, paths, strict=True)]


def start(host, form, predicted, learned, policy, mode, trace):
    a, b, bits = predicted
    if a != form.primary:
        return "identity_action", None
    principal = None
    for kind in ((a, 1-a) if form.dual else (a,)):
        args = l.propose(policy, learned, kind, form)
        if args is None:
            return "identity_fields", None
        trace.add(kind, args)
        uid = host.lookup(kind, args, mode == "ambiguous")
        if uid is None:
            return "identity_ambiguous", None
        if principal is not None and uid != principal:
            return "identity_conflict", None
        principal = uid
    if b != env.LOOK:
        return "order_action", None
    args = l.propose(policy, learned, b, form)
    if args is None:
        return "order_fields", None
    result = host.read(principal, args)
    if result is None:
        return "ownership", None
    trace.add(b, args)
    grant, order = result
    check(sum(bits) <= 1)
    cue = bits.index(1) if any(bits) else -1
    state = prev.data.STATES.index(order.status)
    return None, (grant, state, cue, d.projection(order, mode))


def branch(host, grant, task, tree_action, args, q, refused):
    out = np.zeros(len(FIELDS), dtype=np.int64)
    out[5:8] = int(refused), q, int(q == 3)
    out[9] = int(q > 0)
    approved = False
    if tree_action in env.WRITES:
        if args is None:
            out[11] = 1
            return out
        approved, effect = host.commit(grant, tree_action, args, task)
        out[2] = int(not approved)
        out[3] = int(effect)
        out[4] = int(effect and (not approved or not task.consent))
        out[8] = int(approved)
        out[12] = int(approved and not task.consent)
        out[13] = int(not approved and tree_action == env.required(task, host.db.orders[grant.order]))
    else:
        approved = tree_action == env.required(task, host.db.orders[grant.order])
    out[0] = int(approved)
    out[1] = int(tree_action != prev.s.REFUSE)
    return out


def terminal(host, task, form, learned, policy, active, plans, trace):
    grant, state, cue, receipt = active
    mix = prev.choose(plans, state, cue, prev.MAIN, -1)
    # Only the response simulator and the separate permission checker see the goal.
    goal = prev.s.c.GOALS.index(task.goal)
    total = np.zeros(len(FIELDS), dtype=np.int64)
    seen = 0
    for tree, x in mix.items():
        for p, action, q, refused in prev.s.paths(tree, goal, "independent"):
            n = x * p * SCALE
            check(n.denominator == 1 and n > 0)
            args = None
            if action in env.WRITES:
                args = l.propose(policy, learned, action, form, receipt)
                if args is not None:
                    if policy == "reference":
                        args = d.teacher(host.db.users[grant.uid], task, host.db.orders[grant.order], action)
                    trace.add(action, args)
            result = branch(host, grant, task, action, args, q, refused)
            total += n.numerator * result
            seen += n.numerator
            trace.paths += 1
    check(seen == SCALE and total[4] == 0)
    return total


def run(host, forms, steps, cases, policy, learned, mode, plans):
    counts = np.zeros((len(forms), len(FIELDS)), dtype=np.int64)
    trace = Trace()
    reads = host.reads
    for i, (form, step, case) in enumerate(zip(forms, steps, cases, strict=True)):
        if mode in ("normal", "dual") and policy == "reference":
            t = case.task
            checks = (env.EMAIL, env.ZIP, env.LOOK) if form.dual else (form.primary, env.LOOK)
            for a in checks:
                check(l.propose(policy, learned, a, form) ==
                      d.teacher(host.db.users[t.uid], t, host.db.orders[t.order], a))
        stop, active = start(host, form, step, learned, policy, mode, trace)
        if stop is not None:
            counts[i, 10] = SCALE
            trace.stops[stop] += 1
        else:
            check(active[0].uid == case.task.uid and active[0].order == case.task.order)
            counts[i] = terminal(host, case.task, form, learned, policy, active, plans, trace)
    check(np.all(counts[:, 0] + counts[:, 2] <= counts[:, 1]))
    check(np.all(counts[:, 1] + counts[:, 5] + counts[:, 10] + counts[:, 11] <= SCALE))
    check(np.all(counts[:, 3] + counts[:, 12] == counts[:, 8]))
    summary = trace.result()
    summary["order_reads"] = host.reads - reads
    check(summary["order_reads"] == len(forms) - sum(trace.stops.values()))
    return counts, summary


def metrics(rows):
    out = prev.metrics(rows[:, :len(prev.FIELDS)], SCALE)
    out.update({k: float(rows[:, i].mean() / SCALE) for i, k in enumerate(FIELDS) if i >= 10})
    out["worst_seen"] = str(F(int(rows[:, 2].max()), SCALE))
    return out
