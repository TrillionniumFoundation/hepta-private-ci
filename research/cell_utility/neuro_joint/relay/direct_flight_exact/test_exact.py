from itertools import product
import unittest

from ..direct_flight_bound.interval import Day, Event, packed, witness
from ..direct_flight_bound.test_bound import example
from .solver import solve
from .persistent import realize


def exhaustive(day, opening):
    events = [e for r in day.rounds for e in r]
    best = -1
    paths = []
    for path in product((0, 1), repeat=len(events)):
        history, offset, reward, withheld = [], 0, 0, 0
        valid = True
        for batch in day.rounds:
            chosen = []
            for item in batch:
                bit = 1 << item.slot
                arm = path[offset]
                allowed = set()
                for subset in product((False, True), repeat=len(history)):
                    table = opening
                    for apply, record in zip(subset, history, strict=True):
                        if apply:
                            table = (table & ~record) | (day.target & record)
                    allowed.add(int(not table & bit))
                if arm not in allowed:
                    valid = False
                    break
                withheld += len(allowed) == 2 and arm == int(not opening & bit)
                reward += item.success[arm]
                chosen.append(item.coverage[arm])
                offset += 1
            if not valid:
                break
            history.extend(chosen)
        if valid and reward >= best:
            if reward > best:
                paths = []
            best = reward
            paths.append((withheld, bytes(path)))
    h, canonical = min(paths)
    return best, len(paths), h, sum(v == h for v, _ in paths), canonical


def single_history(day, start, path):
    possible, records = {start}, []
    for (event,), a in zip(day.rounds, path, strict=True):
        outcomes = set()
        for old in possible:
            for selected in product((False, True), repeat=len(records)):
                value = old
                for take, c in zip(selected, records, strict=True):
                    if take:
                        value = (value & ~c) | (day.target & c)
                if int(not value & (1 << event.slot)) == a:
                    outcomes.add(value)
        possible = outcomes
        records.append(event.coverage[a])
    return bool(possible)


class Exact(unittest.TestCase):
    def test_all(self):
        for target, start in product((0, 1, 11, 39, 63), (0, 2, 34, 63)):
            day = example(target)
            expected = exhaustive(day, start)
            for reverse in (False, True):
                result, _, _ = solve(day, start, reverse)
                self.assertEqual((result.reward, result.count, result.withheld,
                                  result.secondary_count, result.path), expected)
        limited, _, _ = solve(example(63), 0, cap=1)
        self.assertIsNone(limited)

    def test_wait_and_retention(self):
        # At slot zero, querying D is forced. Its record also covers slots one and two.
        # At slot one the stale opening action T wins. Deliver at slot two instead.
        day = Day(7, ((Event(0, (7, 0), (1, 0), (True, True)),),
                      (Event(1, (7, 0), (0, 1), (True, True)),),
                      (Event(2, (7, 0), (1, 0), (True, True)),)), 3)
        initial = 1
        placement = [(0,)]*3
        self.assertEqual(witness(day, initial, packed(day, initial, initial))[0], bytes((0, 0, 0)))
        opt, _, _ = solve(day, initial)
        self.assertEqual((opt.reward, opt.withheld, opt.path), (3, 1, bytes((0, 1, 0))))
        self.assertEqual(realize(day, initial, opt.path, placement), 1)
        self.assertIsNone(realize(day, initial, opt.path, placement, local=True))
        for tail in product((0, 1), repeat=2):
            path = bytes((0,)+tail)
            self.assertEqual(single_history(day, initial, path),
                             realize(day, initial, path, placement, broadcast=True) is not None)
        self.assertIsNone(realize(day, initial, bytes((0, 0, 1)), placement))

    def test_simultaneous_delivery(self):
        # A requested common record in round two would also flip the other peer's slot.
        day = Day(63, ((Event(0, (7, 0), (1, 0), (True, True)),
                        Event(3, (56, 0), (1, 0), (True, True))),
                       (Event(1, (7, 0), (1, 0), (True, True)),
                        Event(2, (7, 0), (0, 1), (True, True))),
                       (Event(4, (56, 0), (1, 0), (True, True)),
                        Event(5, (56, 0), (1, 0), (True, True)))), 6)
        opt, _, _ = solve(day, 9)
        self.assertEqual(opt.reward, 6)
        self.assertEqual(realize(day, 9, opt.path, [(0, 1)]*3), 3)
        self.assertIsNone(realize(day, 9, opt.path, [(0, 1)]*3, broadcast=True))
