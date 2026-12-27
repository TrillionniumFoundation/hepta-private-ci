"""Exact finite-graph planning and binary-payment evaluation; no Actor."""
from collections import defaultdict
from fractions import Fraction as F
import value_core as core


def max_dp(law):
    n = law['n']
    values, q, bitsets, gaps = [F(0)]*n, [None]*n, [0]*n, [None]*n
    actions = bytearray(n)
    for i in range(n-1, -1, -1):
        row = [None]*6
        for a, legal in enumerate(law['masks'][i]):
            if not legal:
                continue
            if a in (0, 4, 5):
                row[a] = law['rewards'][i][a]
            else:
                row[a] = core.bounded(sum((p*(values[j]-fee)
                    for p, j, fee in law['edges'][i][a]), F(0)))
        values[i] = max(v for v in row if v is not None)
        optimal = [a for a, v in enumerate(row) if v == values[i]]
        actions[i] = optimal[0]
        bitsets[i] = sum(1 << a for a in optimal)
        gaps[i] = [None if v is None else core.bounded(values[i]-v) for v in row]
        q[i] = row
    return bytes(actions), dict(values=list(map(str, values)),
        q=[[None if x is None else str(x) for x in row] for row in q],
        optimal_actions_bitset=bitsets,
        gaps=[[None if x is None else str(x) for x in row] for row in gaps])


def posterior_canonical(law, posterior):
    rewards = []
    for i, p in enumerate(posterior):
        if not 0 <= p <= 1:
            raise ValueError('posterior probability')
        r = law['rewards'][i].copy()
        r[0], r[4], r[5] = F(0), 1-2*p, 2*p-1
        rewards.append(r)
    return dict(law, rewards=rewards)


def complete_pmf(law, posterior, actions, changed, bucket_cap=10000):
    n = law['n']
    masses = [defaultdict(F) for _ in range(n)]
    masses[0][F(0)] = F(1)
    unhit, occupancy = [F(0)]*n, [F(0)]*n
    unhit[0] = F(1)
    payoff, firsthit = defaultdict(F), {}
    calls = continuation = fees = terminal_checks = F(0)
    bucket_entries, path_edges = 1, 0

    def add(mapping, key, value):
        nonlocal bucket_entries
        if not value:
            return
        if key not in mapping:
            bucket_entries += 1
            if bucket_entries > bucket_cap:
                raise OverflowError('complete PMF bucket cap; no pruning')
        mapping[key] = core.bounded(mapping[key]+value)

    for i, a in enumerate(actions):
        if not law['masks'][i][a]:
            raise ValueError('illegal PMF action')
        occupancy[i] = core.bounded(sum(masses[i].values(), F(0)))
        calls = core.bounded(calls+occupancy[i])
        if a in (4, 5):
            terminal_checks = core.bounded(terminal_checks+occupancy[i])
        if i in changed:
            firsthit[i] = unhit[i]
            unhit[i] = F(0)
        if a in (0, 4, 5):
            for cost, mass in masses[i].items():
                if a == 0:
                    add(payoff, -cost, mass)
                else:
                    correct = posterior[i] if a == 5 else 1-posterior[i]
                    add(payoff, 1-cost, mass*correct)
                    add(payoff, -1-cost, mass*(1-correct))
        else:
            continuation = core.bounded(continuation+occupancy[i])
            for probability, child, fee in law['edges'][i][a]:
                if not probability:
                    continue
                unhit[child] = core.bounded(unhit[child]+unhit[i]*probability)
                fees = core.bounded(fees+occupancy[i]*probability*fee)
                for cost, mass in masses[i].items():
                    add(masses[child], core.bounded(cost+fee), mass*probability)
                    path_edges += 1
    if sum(payoff.values(), F(0)) != 1 or calls != continuation+1:
        raise ArithmeticError('complete unit PMF/call identity')
    mean = core.bounded(sum((r*p for r, p in payoff.items()), F(0)))
    return dict(occupancy=occupancy, firsthit=firsthit, payoff=dict(payoff), mean=mean,
                calls=calls, continuation=continuation, fees=fees,
                terminal_certificate_calls=terminal_checks,
                bucket_entries=bucket_entries, path_edges=path_edges,
                cvar95=core.cvar_loss(payoff, F(95, 100)))
