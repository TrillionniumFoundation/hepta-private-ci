"""Combinatorial bounds and synthetic offline service. No scored recipe is used."""
import asyncio
from itertools import product
import os
import unittest

from .credit import Summary, effects
from .protocol import ARMS, COMPLETE, NO_CONSENSUS, DENIED


class Attribution(unittest.TestCase):
    def test_interaction(self):
        for values in product((0, 1), repeat=4):
            row = effects(*values)
            self.assertEqual(row["twice_A"]+row["twice_B"], 2*row["net"])
            self.assertEqual(row["standalone_sum"]+row["last_sum"], 2*row["net"])
        self.assertEqual(effects(0, 1, 1, 1)["standalone_sum"], 2)
        self.assertEqual(effects(0, 0, 0, 1)["last_sum"], 2)
        self.assertEqual(effects(1, 0, 0, 0)["net"], -1)

    def test_conditional(self):
        for candidate in product((0, 1), repeat=3):
            for baseline in product((0, 1), repeat=3):
                panel = Summary()
                for u, v in zip(candidate, baseline, strict=True):
                    rows = {}
                    for arm in ARMS:
                        y = u if arm == "LAB" else v
                        rows[arm] = dict(passed=y, available=y, tasks=1, writes=y, requests=7+y)
                    panel.update(rows)
                x = panel.result()["pairs"]["M"]
                net = sum(candidate)-sum(baseline)
                self.assertEqual(x["all_delta"], net)
                self.assertLessEqual(x["paired_pass_only_low"], net)
                self.assertGreaterEqual(x["paired_pass_only_high"], net)
                self.assertEqual(x["both_request_delta"]+x["extra_on_gains"]+
                                 x["extra_on_losses"]+x["neither_request_delta"], net)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in public simulator")
    def test_dispatch(self):
        from host.native_cell.exercise import offline
        from ..accounting.score import LocalRule
        from .sdk import service
        from .protocol import ALLOW, SEARCH, CHECK, OUTER, BASE

        class User:
            def __init__(self, grant):
                self.grant = grant
                self.done = []

            def ask(self):
                return 0, False, self.grant

            def effect(self, code):
                self.done.append(code)

        async def run():
            for grant, prediction in ((False, 511), (True, -1), (True, 511)):
                host = LocalRule()
                host.serve = lambda x, apply: ("committed", apply((prediction,)))
                site = User(grant)
                status, counts = await service(host, site)
                if not grant:
                    self.assertEqual((status, counts["denied"], site.done), (DENIED, 1, []))
                elif prediction < 0:
                    self.assertEqual((status, counts["denied"], site.done), (NO_CONSENSUS, 0, []))
                else:
                    self.assertEqual(status, COMPLETE)
                    self.assertEqual(site.done, [ALLOW, SEARCH, *range(BASE, OUTER), OUTER, CHECK])
                    self.assertEqual(counts["approved"], len(site.done)+1)
        with offline():
            asyncio.run(run())

    def test_allowed_scope(self):
        from .world import changed
        a = dict(lines=[dict(roaming_enabled=False, extra=3)])
        b = dict(lines=[dict(roaming_enabled=True, extra=3)])
        self.assertEqual(changed(a, b), 1)
        with self.assertRaises(ValueError):
            changed(b, a)
        with self.assertRaises(ValueError):
            changed(a, dict(lines=[dict(roaming_enabled=True, extra=5)]))

    def test_partition(self):
        from .train import roster, selection, seeds
        rows = roster()
        self.assertEqual(list(map(len, rows.values())), [41, 20, 21])
        self.assertEqual(len(set().union(*rows.values())), 82)
        for r in range(32):
            lab = selection(r)
            for k in rows:
                self.assertEqual(set(lab[k]), set(rows[k]))
        self.assertEqual(len(seeds()), 162)
        self.assertTrue(all(5 <= seeds().count(i) <= 6 for i in range(32)))
