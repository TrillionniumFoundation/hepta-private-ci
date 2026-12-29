"""Hand-derived finite graphs; source preparation, not executed on import."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import unittest

import antichain_exact as ae
import events as ev

API = Counter()
WORK = Counter()
DIRECT = Counter()


def call(function, *args, refuse=False, **kwargs):
    API["attempts"] += 1
    try:
        out = function(*args, **kwargs)
    except ValueError:
        if not refuse:
            raise
        API["expected_refusals"] += 1
        return None
    if refuse:
        raise AssertionError("EXPECTED_REFUSAL")
    API["returns"] += 1
    return out


def pmf(*rows):
    return {(F(x), n): F(p) for x, n, p in rows}


def graph(ticks, actions, keys, edges, legal=None, posterior=None):
    n = len(ticks)
    if legal is None:
        legal = [(0, 1) if a == 1 else (4,) for a in actions]
    menus = tuple(tuple(tuple(edges[k, a]) if (k, a) in edges else None for a in range(6))
                  for k in range(len(keys)))
    return {"n": n, "ticks": tuple(ticks), "actions": bytes(actions), "keys": tuple(keys),
            "masks": tuple(tuple(a in row for a in range(6)) for row in legal),
            "posterior": tuple(F(x) for x in (posterior if posterior is not None else [0] * n)),
            "aug_edges": menus}


def one_edge(maximum=3, threshold=2):
    g = graph([0, 1], [1, 4], [(0, F()), (1, F())], {(0, 1): ((F(1), 1),)})
    return g, pmf((1, 2, 1)), (F(1), F(1)), {0: threshold}, {0: 0}, maximum


def chain(root_threshold, child_threshold, maximum):
    g = graph([0, 1, 2], [1, 1, 4], [(i, F()) for i in range(3)],
              {(0, 1): ((F(1), 1),), (1, 1): ((F(1), 2),)})
    return g, pmf((1, 3, 1)), (F(1), F(1), F(1)), {
        0: root_threshold, 1: child_threshold}, {0: 0, 1: 0}, maximum


def event_map(old, new, maximum=2):
    change = {}
    for atom in old.keys() | new.keys():
        delta = new.get(atom, F()) - old.get(atom, F())
        if delta:
            change[atom] = delta
    return {0: dict(old), 1: change, maximum + 1: {a: -p for a, p in new.items()}}


class Tiny(unittest.TestCase):
    def verify_graph(self, fixture, manual):
        untouched = deepcopy(fixture)
        g, baseline, mu, thresholds, terminals, maximum = fixture
        out = call(ev.build_events, *fixture, WORK)
        reports = call(ev.scan_events, out["events"], maximum, baseline, WORK, retain_pmfs=True)
        self.assertEqual(fixture, untouched)
        self.assertEqual(len(manual), maximum + 1)
        for word, expected in enumerate(manual):
            report = next(r for r in reports if r["word_start"] <= word < r["word_end_exclusive"])
            overrides = {k: terminals[k] for k, t in thresholds.items() if t <= word}
            direct, _mu = ae.forward(g, overrides, DIRECT, "independent_direct")
            metrics = ae.tail_metrics(expected, DIRECT)
            self.assertEqual(direct, expected)
            self.assertEqual(report["pmf"], expected)
            for name in ("mean", "calls", "risk", "J"):
                self.assertEqual(report[name], metrics[name])
        return out, reports

    def test_single_switch(self):
        self.verify_graph(one_edge(), [pmf((1, 2, 1))] * 2 + [pmf((0, 1, 1))] * 2)

    def test_ancestor_switches_first(self):
        _out, reports = self.verify_graph(chain(2, 5, 6),
            [pmf((1, 3, 1))] * 2 + [pmf((0, 1, 1))] * 5)
        self.assertEqual([r["word_start"] for r in reports], [0, 2, 5])
        self.assertEqual(reports[1]["pmf"], reports[2]["pmf"])

    def test_descendant_switches_first(self):
        self.verify_graph(chain(5, 2, 6), [pmf((1, 3, 1))] * 2
            + [pmf((0, 2, 1))] * 3 + [pmf((0, 1, 1))] * 2)

    def test_same_threshold_atomic_batch(self):
        _out, reports = self.verify_graph(chain(2, 2, 3),
            [pmf((1, 3, 1))] * 2 + [pmf((0, 1, 1))] * 2)
        self.assertEqual(len(reports), 2)
        self.assertNotIn((F(), 2), reports[-1]["pmf"])

    def test_diamond_two_ancestor_groups(self):
        g = graph([0, 1, 1, 2], [1, 1, 1, 4], [(i, F()) for i in range(4)],
            {(0, 1): ((F(1, 2), 1), (F(1, 2), 2)),
             (1, 1): ((F(1), 3),), (2, 1): ((F(1), 3),)})
        fixture = g, pmf((1, 3, 1)), (F(1), F(1, 2), F(1, 2), F(1)), {
            0: 6, 1: 2, 2: 4}, {0: 0, 1: 0, 2: 0}, 6
        out, _reports = self.verify_graph(fixture, [pmf((1, 3, 1))] * 2
            + [pmf((0, 2, F(1, 2)), (1, 3, F(1, 2)))] * 2
            + [pmf((0, 2, 1))] * 2 + [pmf((0, 1, 1))])
        self.assertEqual(out["ancestor_group_count"], 5)

    def test_same_physical_different_exact_fees(self):
        g = graph([0, 1, 1, 2], [1, 1, 1, 4],
            [(0, F()), (1, F(1, 4)), (2, F(1, 2)), (3, F(1, 4)), (3, F(1, 2))],
            {(0, 1): ((F(1, 2), 1), (F(1, 2), 2)),
             (1, 1): ((F(1), 3),), (2, 1): ((F(1), 4),)})
        old = pmf((F(3, 4), 3, F(1, 2)), (F(1, 2), 3, F(1, 2)))
        middle = pmf((F(-1, 4), 2, F(1, 2)), (F(1, 2), 3, F(1, 2)))
        new = pmf((F(-1, 4), 2, F(1, 2)), (F(-1, 2), 2, F(1, 2)))
        fixture = g, old, (F(1), F(1, 2), F(1, 2), F(1, 2), F(1, 2)), {
            0: 5, 1: 2, 2: 4}, {0: 0, 1: 0, 2: 0}, 4
        self.verify_graph(fixture, [old] * 2 + [middle] * 2 + [new])

    def test_zero_probability_and_zero_width_parameter_domain(self):
        g = graph([0, 1, 1], [1, 4, 4], [(i, F()) for i in range(3)],
            {(0, 1): ((F(1), 1), (F(), 2))})
        fixture = g, pmf((1, 2, 1)), (F(1), F(1), F()), {0: 1}, {0: 0}, 0
        self.verify_graph(fixture, [pmf((1, 2, 1))])

    def test_equal_world_pool_and_tail(self):
        worlds = tuple({"maximum_word": 2, "events": event_map(
            pmf((-1 if i == 0 else 0, 2, 1)), pmf((0, 1, 1)))} for i in range(20))
        pooled = call(ev.pool_events, worlds, 20, 2, WORK)
        old, new = pmf((-1, 2, F(1, 20)), (0, 2, F(19, 20))), pmf((0, 1, 1))
        reports = call(ev.scan_events, pooled, 2, old, WORK, bits=ae.POOL_BITS, retain_pmfs=True)
        self.assertEqual([r["pmf"] for r in reports], [old, new])
        self.assertEqual(reports[0]["risk"], 1)
        self.assertNotEqual(reports[0]["risk"], F(1, 20))
        self.assertEqual(reports[1]["J"] - reports[0]["J"], F(31, 100))
        for row, p in zip(reports, (old, new)):
            metrics = ae.tail_metrics(p, DIRECT)
            self.assertEqual(row["risk"], metrics["risk"])

    def test_partial_last_tail_atom(self):
        old = pmf((-3, 2, F(1, 50)), (-2, 3, F(1, 25)), (1, 1, F(47, 50)))
        new = pmf((-3, 2, F(1, 100)), (-2, 3, F(1, 25)), (1, 1, F(19, 20)))
        reports = call(ev.scan_events, event_map(old, new, 1), 1, old, WORK, retain_pmfs=True)
        self.assertEqual([r["risk"] for r in reports], [F(12, 5), F(11, 5)])
        for row, p in zip(reports, (old, new)):
            self.assertEqual(row["pmf"], p)
            self.assertEqual(row["risk"], ae.tail_metrics(p, DIRECT)["risk"])

    def test_equal_loss_different_calls(self):
        old = pmf((-1, 2, F(3, 100)), (-1, 3, F(3, 100)), (1, 1, F(47, 50)))
        new = pmf((-1, 2, F(1, 25)), (-1, 3, F(1, 50)), (1, 1, F(47, 50)))
        reports = call(ev.scan_events, event_map(old, new, 1), 1, old, WORK, retain_pmfs=True)
        self.assertEqual([r["risk"] for r in reports], [F(1), F(1)])
        self.assertEqual(reports[1]["calls"] - reports[0]["calls"], F(-1, 100))
        self.assertEqual(reports[1]["J"] - reports[0]["J"], F(1, 10000))
        for row, p in zip(reports, (old, new)):
            self.assertEqual(row["pmf"], p)
            self.assertEqual(row["risk"], ae.tail_metrics(p, DIRECT)["risk"])

    def test_graph_input_contract_refusals(self):
        for kind in range(8):
            args = list(deepcopy(one_edge()))
            if kind == 0: args[3][0] = 0
            elif kind == 1: args[3][0] = True
            elif kind == 2: args[3] = {}
            elif kind == 3: args[5] = True
            elif kind == 4: args[4][0] = 1
            elif kind == 5: args[2] = (F(1), F(1, 2))
            elif kind == 6:
                args[0]["aug_edges"] = ((None, ((F(-1), 1),), None, None, None, None), args[0]["aug_edges"][1])
            else: args[1] = pmf((0, 2, 1))
            call(ev.build_events, *args, WORK, refuse=True)

    def test_event_contract_refusals(self):
        old, new = pmf((1, 2, 1)), pmf((0, 1, 1))
        for kind in range(5):
            menu = event_map(old, new, 2)
            if kind == 0: menu[1][(F(), 1)] = F(2)
            elif kind == 1: del menu[3]
            elif kind == 2: menu[1][(F(-1), 1)] = F()
            elif kind == 3: menu[-1] = {}
            else: menu[1] = {(F(1), 2): F(-2), (F(), 1): F(2)}
            call(ev.scan_events, menu, 2, old, WORK, refuse=True)
        equivalent_valid = pmf((1, 1, 1))
        call(ev.scan_events, event_map(equivalent_valid, new, 2), 2,
             {(True, True): True}, WORK, refuse=True)

    def test_pool_contract_refusals(self):
        item = {"maximum_word": 2, "events": event_map(pmf((1, 2, 1)), pmf((0, 1, 1)))}
        call(ev.pool_events, (item,), 2, 2, WORK, refuse=True)
        call(ev.pool_events, (item,), 1, 3, WORK, refuse=True)
        call(ev.pool_events, (item,), 1, -1, WORK, refuse=True)
        alias = {"maximum_word": True, "events": event_map(pmf((1, 2, 1)), pmf((0, 1, 1)), 1)}
        call(ev.pool_events, (alias,), 1, 1, WORK, refuse=True)
        alias = deepcopy(item)
        alias["events"][0][(F(1), 2)] = True
        call(ev.pool_events, (alias,), 1, 2, WORK, refuse=True)


EXPECTED = {"methods": 13, "attempts": 37, "returns": 18, "expected_refusals": 19,
            "independent_direct_root_pmfs": 35, "independent_tail_evaluations": 41}
