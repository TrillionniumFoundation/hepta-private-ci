"""Exact per-query reader DP on the remaining support differences."""
from dataclasses import dataclass
from itertools import product

from ..direct_flight.simulator import check


@dataclass(frozen=True, slots=True)
class Optimum:
    reward: int
    count: int
    withheld: int
    secondary_count: int
    path: bytes


def merge(left, right):
    if left is None or left.reward < right.reward:
        return right
    if left.reward > right.reward:
        return left
    winner = min(left, right, key=lambda v: (v.withheld, v.path))
    copies = sum(p.secondary_count for p in (left, right) if p.withheld == winner.withheld)
    return Optimum(winner.reward, left.count+right.count, winner.withheld, copies, winner.path)


def solve(day, opening, reverse=False, width=65536, cap=1000000):
    future = day.target ^ opening
    live = {0: Optimum(0, 1, 0, 1, b"")}
    peak, transitions = 1, 0
    for batch in day.rounds:
        slots = [1 << item.slot for item in batch]
        future &= ~sum(slots)
        defaults = tuple(int(not opening & bit) for bit in slots)
        nxt = {}
        for state in sorted(live, reverse=reverse):
            prior = live[state]
            options = [(1, 0) if reverse else (0, 1) for _ in batch]
            for i, bit in enumerate(slots):
                if not (state & bit):
                    options[i] = (defaults[i],)
            for choices in product(*options):
                if transitions == cap:
                    return None, peak, transitions
                transitions += 1
                score, withheld, covered = prior.reward, prior.withheld, state
                for i, item in enumerate(batch):
                    a = choices[i]
                    score += item.success[a]
                    withheld += bool(state & slots[i]) and a == defaults[i]
                    covered |= item.coverage[a]
                key = covered & future
                candidate = Optimum(score, prior.count, withheld, prior.secondary_count,
                                    prior.path+bytes(choices))
                nxt[key] = merge(nxt.get(key), candidate)
                peak = max(peak, len(nxt))
                if peak > width:
                    return None, peak, transitions
        live = nxt
    check(set(live) == {0}, "no remaining slots")
    return live[0], peak, transitions


def check_path(day, opening, optimum, bound):
    """Read one earlier whole record where required. Otherwise use the opening."""
    records = []
    cursor = reward = erased = used = 0
    first = None
    for round_id, batch in enumerate(day.rounds):
        produced = []
        for item in batch:
            a = optimum.path[cursor]
            check(bound.actions[cursor] & (1 << a), "allowed action")
            bit = 1 << item.slot
            changed = (opening ^ day.target) & bit
            wants = a != int(not opening & bit)
            earlier = next((v for v in records if v & bit), None) if changed else None
            if wants:
                check(earlier is not None, "earlier record exists")
                observed = (opening & ~earlier) | (day.target & earlier)
                used += 1
            else:
                observed = opening
                if earlier is not None:
                    erased += 1
                    if first is None:
                        first = round_id+1
            check(a == int(not observed & bit), "independent reader")
            produced.append(item.coverage[a])
            reward += item.success[a]
            cursor += 1
        records.extend(produced)
    terminal = opening
    for coverage in records:
        terminal = (terminal & ~coverage) | (day.target & coverage)
    check(terminal == bound.low == bound.high and reward == optimum.reward
          and erased == optimum.withheld and cursor == len(optimum.path), "day witness")
    return used, first
