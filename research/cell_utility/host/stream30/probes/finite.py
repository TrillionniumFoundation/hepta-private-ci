"""Check all 9**6 availability/confirmation assignments for a fixed six-opportunity version."""
from collections import Counter
from itertools import product
import json


def run(items, recycle):
    held = 0
    queue = Counter()
    sent = scans = used = fixed = 0
    peak = 0
    for j, (state, when) in enumerate(items):
        held -= queue[j]
        assert 0 <= held <= 2
        if held == 2:
            continue
        sent += 1
        held += 1
        peak = max(peak, held)
        scans += int(state > 0)
        used += int(state == 2)
        if state == 2 and recycle and when < 2:
            queue[j+(1 if when == 0 else 3)] += 1
            if when == 0 or j+3 < len(items):
                fixed += 1
        assert 0 <= scans-used <= held <= 2
        assert sum(queue[k] for k in queue if k <= j) == sent-held
    return sent, scans, used, fixed, peak


def census(recycle):
    # Every assigned position has three possible completion outcomes and three approval times.
    # Suppressed positions keep their counterfactual assignments in the enumeration.
    # A state stores sent, scans, actually used, due confirmations and peak reserved.
    start = (0, 0, 0, (0, 0, 0), 0)
    frontier = Counter({start: 1})
    checks = []
    for step in range(6):
        following = Counter()
        for (s, v, h, queue, peak), weight in frontier.items():
            arrived, later, last = queue
            left = arrived
            if s-left == 2:
                following[(s, v, h, (arrived+later, last, 0), peak)] += 9*weight
                continue
            for outcome, ack in product(range(3), repeat=2):
                take = int(outcome == 2)
                refund = take and recycle
                updated = (arrived+later+int(refund and ack == 0),
                           last, int(refund and ack == 1))
                following[(s+1, v+int(outcome > 0), h+take, updated,
                           max(peak, s+1-left))] += weight
        frontier = following
        score = Counter()
        for (s, v, h, queue, peak), weight in frontier.items():
            assert 0 <= h <= v <= s and h >= sum(queue) and 0 <= v-h <= s-queue[0] <= peak <= 2
            if not recycle:
                assert s <= 2 and sum(queue) == 0
            score[v-h] += weight
        assert sum(score.values()) == 9**(step+1)
        checks.append([score[i] for i in range(3)])
    return checks


def verify():
    bad = [(1, 0)]*2+[(2, 0)]*4
    assert run(bad, True) == (2, 2, 0, 0, 2)
    assert run([(2, 0)]*6, True) == (6, 6, 6, 6, 1)
    assert run([(2, 2)]*6, True) == (2, 2, 2, 0, 2)
    assert run([(2, 1)]*6, True) == (4, 4, 4, 2, 2)
    return {k: census(k == "refund") for k in ("fixed", "refund")}


if __name__ == "__main__":
    print(json.dumps(verify()))
