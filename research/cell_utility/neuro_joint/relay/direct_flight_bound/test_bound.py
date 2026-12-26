from itertools import product
import unittest

from .interval import Day, Event, packed, scalar, witness


def example(target):
    batches = []
    for pair in ((0, 3), (1, 4), (2, 5)):
        batch = []
        for slot in pair:
            triple = 7 << (3*(slot//3))
            transfer = target & ~triple
            feasible = bool(target & (1 << slot))
            preferred = slot != 1 and feasible
            batch.append(Event(slot, (triple, transfer), (int(preferred), int(not preferred)), (feasible, True)))
        batches.append(tuple(batch))
    return Day(target, tuple(batches), 6)


def enumerate_states(day, initial):
    reached = {(initial, ()): 0}
    action_union = []
    for batch in day.rounds:
        actual = [0]*len(batch)
        advanced = {}
        for (start, history), value in reached.items():
            choices = []
            for j, e in enumerate(batch):
                allowed = set()
                for selected in product((False, True), repeat=len(history)):
                    state = start
                    for used, known in zip(selected, history, strict=True):
                        if used:
                            state = (state & ~known) | (day.target & known)
                    action = 1-((state >> e.slot) & 1)
                    actual[j] |= 1 << action
                    allowed.add(action)
                choices.append(allowed)
            for actions in product(*choices):
                additions = tuple(e.coverage[a] for a, e in zip(actions, batch, strict=True))
                gain = sum(e.success[a] for a, e in zip(actions, batch, strict=True))
                key = start, history+additions
                advanced[key] = max(value+gain, advanced.get(key, 0))
        reached = advanced
        action_union.extend(actual)
    final = {}
    for (x, produced), reward in reached.items():
        for record in produced:
            x = (x & ~record) | (day.target & record)
        final[x] = max(reward, final.get(x, 0))
    return final, action_union


class Certificate(unittest.TestCase):
    def test_all_subsets(self):
        for origin in (0, 1, 8, 35, 63):
            for targets in product((0, 11, 35, 63), repeat=2):
                reachable = {origin: 0}
                low = high = state = origin
                lower = upper = 0
                for target in targets:
                    day = example(target)
                    bound = packed(day, low, high)
                    self.assertEqual(bound, scalar(day, low, high))
                    witness_actions, state = witness(day, state, bound)
                    following = {}
                    for opening, previous in reachable.items():
                        ends, actual = enumerate_states(day, opening)
                        for a, b in zip(actual, bound.actions, strict=True):
                            self.assertEqual(a & ~b, 0)
                        for x, score in ends.items():
                            self.assertEqual(x & ~bound.high, 0)
                            self.assertEqual(bound.low & ~x, 0)
                            following[x] = max(following.get(x, 0), score+previous)
                    low, high, reachable = bound.low, bound.high, following
                    events = [q for batch in day.rounds for q in batch]
                    lower += sum(q.success[a] for q, a in zip(events, witness_actions, strict=True))
                    upper += sum(max(q.success[a] for a in (0, 1) if allow & (1 << a))
                                 for q, allow in zip(events, bound.actions, strict=True))
                    self.assertIn(state, reachable)
                    self.assertGreaterEqual(reachable[state], lower)
                    self.assertGreaterEqual(upper, max(reachable.values()))

    def test_simultaneity(self):
        day = example(63)
        result = packed(day, 0, 0)
        self.assertEqual(result.actions[:2], bytes([2, 2]))
        self.assertEqual(result.actions[2:], bytes([3]*4))
        self.assertEqual(result.low, 63)

    def test_forced_direct(self):
        day = example(0)
        result = packed(day, 36, 36)
        self.assertEqual(result.guaranteed, 63)
        self.assertEqual(result.high, 0)
