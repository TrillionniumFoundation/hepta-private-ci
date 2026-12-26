"""Deterministic staged policies. Each action depends only on the observed subset."""
from itertools import permutations, product

import numpy as np

from teachers import prefix, require
from flex_data import VISITED, BITS, INF, STOP, all_states

BIASES = (-1, 0, 1)
THRESHOLDS = (0, 100, 150, 200, 250, 300, 400, INF)
ALL = 15


def actions(z, available, bank):
    n = len(z)
    zf = z[:, :-1].reshape(n*63, 65).astype(float)
    output = {}
    for key, w in bank.items():
        raw = (zf@w.astype(float)).reshape(n, 63, 7)
        multiple = 4 if key == 16 else 1
        require(abs(raw).max() <= 8*prefix.Q*multiple and (raw == np.rint(raw)).all(), "logit")
        choices = raw[..., :6].copy()
        choices[:, VISITED[:-1]] = -np.inf
        winner = choices.argmax(axis=2)
        diff = raw[:, :, STOP] - choices.max(axis=2)
        for bias in BIASES:
            stop = available[:, :-1] & (diff > -bias*multiple*(prefix.Q//4))
            output[key, bias] = np.where(stop, STOP, winner).astype(np.int8)
    return output


def reach(available, states, a, b, bias):
    n = len(available)
    indices = np.arange(n)
    still = indices
    entered = np.zeros(n, dtype=np.int64)
    before, after = states[a, bias], states[b, bias]
    for _ in range(6):
        if not len(still):
            break
        current = entered[still]
        decision = np.where(available[still, current], after[still, current], before[still, current])
        keep = decision != STOP
        still = still[keep]
        chosen = decision[keep]
        require(not VISITED[entered[still], chosen].any(), "duplicate query")
        entered[still] |= BITS[chosen]
    return entered


def performance(visible, truth, selected):
    found = visible[np.arange(len(selected)), selected]
    ok = (found == truth) & ((found < INF) | (selected == 63))
    calls = VISITED[selected].sum(axis=1)
    return 10*ok-calls, ok, calls


def run(visible, states, policy):
    enter = reach(visible < INF, states, *policy)
    return performance(visible, visible[:, 63], enter), enter


def rule(table, order, cap):
    """Stop at the first sufficient answer, otherwise complete all six."""
    available = table[:, order]
    reached = (available <= cap) & (available < INF)
    calls = np.where(reached.any(axis=1), reached.argmax(axis=1)+1, 6)
    prices = np.minimum.accumulate(available, axis=1)[np.arange(len(table)), calls-1]
    ok = prices == table.min(axis=1)
    return 10*ok-calls, ok, calls


def top_rule(table):
    best = None
    for order in permutations(range(6)):
        for cutoff in THRESHOLDS:
            net, _, n = rule(table, order, cutoff)
            current = (int(net.sum()), -int(n.sum()))
            if best is None or current > best:
                best = current
                choice = (order, cutoff)
    return dict(net=best[0], calls=-best[1], order=list(choice[0]), cutoff=choice[1])


def dependencies(policy):
    a, b, _ = policy
    return a | b


def rank(policy, net, calls):
    a, b, bias = policy
    return (-int(net.sum()), int(calls.sum()), 1+int(a != b), dependencies(policy).bit_count(),
            a, b, bias)


def calibrate(req, table, bank):
    z, visible = all_states(req, table)
    states = actions(z, visible < INF, bank)
    ordered = []
    for p in product(range(1, 16), range(1, 16), BIASES):
        (net, _, n), _ = run(visible, states, p)
        ordered.append(rank(p, net, n))
    for k, bias in product((16, 17), BIASES):
        (net, _, n), _ = run(visible, states, (k, k, bias))
        ordered.append(rank((k, k, bias), net, n))
    ordered.sort()
    def choose(test):
        best = next(r for r in ordered if test(r[-3], r[-2]))
        return dict(net=-best[0], calls=best[1], policy=list(best[-3:]))
    records = {str(m): choose(lambda a, b: (a | b) & ~m == 0) for m in range(1, 16)}
    controls = {}
    for key, mask in [("pooled", 15), ("average", 16), ("unique", 17)]:
        controls[key] = choose(lambda a, b: a == b == mask)
    controls["single"] = choose(lambda a, b: a == b and a in (1, 2, 4, 8))
    controls["subset"] = choose(lambda a, b: a == b and a <= 15)
    controls["rule"] = top_rule(table)
    require(all(records[str(m)]["net"] <= records[str(m|i)]["net"]
                for i in (1, 2, 4, 8) for m in range(1, 16)), "non-nested calibration")
    return dict(coalitions=records, controls=controls, candidates=675, fixed_rules=5760)


def direct_decision(base, used, received, bank, policy):
    """Rebuild one prefix without enumerating other masks or their outcomes."""
    from flex_data import LEVELS
    require(used < 63 and sorted(received) == [i for i in range(6) if used & (1 << i)],
            "observations")
    a, b, bias = policy
    price = min(received.values(), default=INF)
    current = price < INF
    bits = list(map(int, base))
    bits.extend(int(i in received) for i in range(6))
    bits.extend(int(received.get(i, INF) < INF) for i in range(6))
    bits.extend(int(current and price >= v) for v in LEVELS)
    key = b if current else a
    logits = np.array([*bits, 1], dtype=np.int64)@bank[key]
    logits[STOP] += bias*(4 if key == 16 else 1)*(prefix.Q//4)
    legal = [i for i in range(6) if i not in received]
    if current:
        legal.append(STOP)
    return max(legal, key=lambda i: logits[i])
