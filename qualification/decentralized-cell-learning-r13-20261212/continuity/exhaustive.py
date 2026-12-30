"""Finite checks for the protocol theorem. No external hosts, clocks or imports."""
from collections import Counter
from copy import deepcopy
from itertools import combinations
import json

from accounting import Event, SOURCE, Register, issue, expected
from witness import MEMBERS, QUORUM
from experiment import invariant


def put(row, i, x):
    return (*row[:i], x, *row[i+1:])


def schedule(n, q, private):
    """One position, distinct proposal numbers, all enabled orderings.

    A witness first writes a promise and returns the accepted number it saw.
    The requester freezes a value at the q-th successful promise. A late
    acceptance may be delivered to a witness outside the preparing majority.
    Each successful acceptance is counted permanently in the history mask,
    even after the witness has moved to a higher ballot.
    """
    m = len(private)
    p0 = (0,)*n
    z = (0,)*m
    states = {(p0, p0, z, z, z)}
    todo = list(states)
    edges = 0
    tally = Counter()
    while todo:
        p, a, ready, high, vote = todo.pop()
        # A prior adopted value can be followed recursively because the
        # sampled ballot was lower and already frozen at the time of prepare.
        actual = []
        for j, prev in enumerate(high):
            actual.append(private[j] if not prev else actual[prev-1])
        chosen = {actual[j] for j, v in enumerate(vote) if v.bit_count() >= q}
        if len(chosen) > 1:
            raise AssertionError("Two decisions")
        tally["chosen" if chosen else "pending"] += 1
        for j in range(m):
            ballot = j + 1
            for i in range(n):
                if ready[j].bit_count() < q:
                    if p[i] >= ballot:
                        continue
                    state = (put(p, i, ballot), a,
                             put(ready, j, ready[j] | 1 << i),
                             put(high, j, max(high[j], a[i])), vote)
                else:
                    if p[i] > ballot or vote[j] & (1 << i):
                        continue
                    state = (put(p, i, ballot), put(a, i, ballot), ready, high,
                             put(vote, j, vote[j] | 1 << i))
                edges += 1
                if state not in states:
                    states.add(state)
                    todo.append(state)
    return dict(witnesses=n, quorum=q, ballots=m, states=len(states), edges=edges,
                chosen=tally["chosen"], pending=tally["pending"], conflicting_decisions=0)


def policy_states():
    """Quotient by request IDs. A replay solely creates a self-loop.

    Keep two independent jobs of one owner group, two versions, one handoff,
    one retirement, and old/new epoch messages in both orders.
    """
    def key(s):
        return (s.retired, tuple(s.epoch), tuple(sorted(s.jobs.items())), tuple(sorted(s.applied)))
    def proposals():
        yield Event("x", "withdraw", SOURCE)
        yield Event("x", "handoff", "registry", 0)
        for j in (0, 3):
            for name in ("one", "two"):
                for e in (0, 1):
                    for op in ("reserve", "cancel"):
                        yield issue("x", op, j, e, name)
                    yield issue("x", "apply", j, e, name, expected(j, name))
                    yield issue("x", "apply", j, e, name, expected(3-j, name))
    commands = tuple(proposals())
    todo = [Register()]
    seen = {key(todo[0])}
    edges = Counter()
    while todo:
        old = todo.pop()
        for cmd in commands:
            s = deepcopy(old)
            response = s.apply(cmd)
            invariant(s)
            if response == "adopted":
                assert not old.retired
                assert cmd.job not in old.applied and s.applied == old.applied | {cmd.job}
                assert old.jobs[cmd.job].name == cmd.name
                assert cmd.receipt == expected(cmd.job, cmd.name)
                assert cmd.epoch == old.epoch[0]
            else:
                assert old.applied == s.applied
            assert old.jobs.keys() <= s.jobs.keys()
            assert all(s.jobs[j].ordinal == x.ordinal and s.jobs[j].name == x.name
                       for j, x in old.jobs.items())
            assert s.retired or not old.retired
            if response == "moved":
                assert old.jobs == s.jobs and s.epoch[0] == old.epoch[0] + 1
            edges[response] += 1
            successor = key(s)
            assert s.apply(cmd) == "repeat" and key(s) == successor
            assert s.first_outcome(cmd) == response
            s.original.clear()
            s.intents.clear()  # quotient: the next command has a new identity
            if successor not in seen:
                seen.add(successor)
                todo.append(s)
    return dict(states=len(seen), commands=len(commands), edges=sum(edges.values()),
                repeated=sum(edges.values()), results=dict(sorted(edges.items())))


def quorum_pairs():
    quorums = list(map(set, combinations(MEMBERS, QUORUM)))
    dist = Counter(len(a & b) for a in quorums for b in quorums)
    assert not dist[0]
    return dict(size=len(quorums), ordered_pairs=sum(dist.values()),
                intersection=dict(sorted(dist.items())))


def study():
    return dict(majorities=quorum_pairs(),
                one_slot=[schedule(3, 2, (0, 1, 2)), schedule(5, 3, (0, 1))],
                accounting=policy_states())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    print(json.dumps(study(), sort_keys=True, indent=2))
