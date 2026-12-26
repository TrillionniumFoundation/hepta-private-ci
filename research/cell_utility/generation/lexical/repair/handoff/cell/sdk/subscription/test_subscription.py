"""Only synthetic and teaching fixtures. No target evaluation."""
import asyncio
from collections import Counter
from fractions import Fraction
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from .policy import approved, choose, donors, bounds, CHOICES


class Subscription(unittest.TestCase):
    def test_fees(self):
        for flags in range(16):
            for q in (2, 3):
                for fee in (0, Fraction(1, 2), 1, Fraction(3, 2), 2, 3):
                    key = choose(flags, q, fee)
                    price = bounds(flags, q, fee)
                    self.assertEqual(price[key], min(price.values()))
                    self.assertEqual(price[key], fee*donors(key)+q*int(not approved(flags, key)))
        self.assertEqual(choose(8, 2), "L")
        self.assertEqual(choose(8, 3), "LAB")
        self.assertEqual(choose(14, 3), "LA")
        self.assertEqual(choose(0, 2), "L")
        self.assertEqual(choose(12, 2), "LB")

    def test_offer(self):
        from ..retain.test_retain import truth
        from .train import sufficient
        live = truth()
        self.assertTrue(sufficient(live, []))
        live[0, 0] = live[0, 3] = True
        self.assertFalse(sufficient(live, [(True, True)+(False,)*6]))
        self.assertTrue(sufficient(live, [(True, True)+(False,)*6, (True, False)+(False,)*6]))

    def test_different_price_from_oracle(self):
        # One donor covers every input. L is uncertain somewhere, but never in this tiny batch.
        self.assertEqual(choose(10, 3), "LA")
        local_realized_cost = 0
        self.assertGreater(donors("LA"), local_realized_cost)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in offline SDK")
    def test_permission(self):
        from host.native_cell.exercise import offline
        from .score import Student
        from .sdk import service
        from ..marginal.protocol import ALLOW, SEARCH, CHECK, COMPLETE, NO_CONSENSUS, DENIED

        class Site:
            def __init__(self, permit):
                self.permit = permit
                self.trace = []

            def ask(self):
                return 0, False, self.permit

            def effect(self, code):
                self.trace.append(code)

        async def run():
            blank = SimpleNamespace(serve=lambda x, apply: ("committed", apply((-1,))))
            for consent in (True, False):
                for compact in (True, False):
                    for host in (None, blank):
                        site = Site(consent)
                        source = Student(host, compact, Counter())
                        status, counts = await service(source, site, compact)
                        if not consent:
                            self.assertEqual(status, DENIED)
                            self.assertFalse(site.trace or source.stats)
                        elif host and not compact:
                            self.assertEqual(status, NO_CONSENSUS)
                            self.assertFalse(site.trace)
                        else:
                            self.assertEqual(status, COMPLETE)
                            self.assertEqual(site.trace[0], ALLOW)
                            self.assertEqual(SEARCH in site.trace, not compact)
                            self.assertEqual(site.trace[-1], CHECK)
                            self.assertEqual(counts["approved"], 1+len(site.trace))
        with offline():
            asyncio.run(run())

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_TEST_REPO"), "public simulation source")
    def test_refresh(self):
        from ..... import fit, simulator as sim
        from ..marginal import world
        from ..marginal.protocol import ALLOW, SEARCH
        repo = Path(os.environ["HEPTA_MMS_TEST_REPO"])
        library = world.library(repo)
        training = sim.inventory(repo, fit.sources(repo)[0])[0]["four"][0]
        info, = [item for item in training.initial if item[0] == "set_user_info"]
        binding = next(a["arguments"] for t in json.loads(sim.blob(repo, "tasks.json"))
                       if [q["func_name"] for q in t["evaluation_criteria"]["env_assertions"] or []]
                       == [sim.GOAL] for a in t["initial_state"]["initialization_actions"]
                       if a["func_name"] == "enable_roaming")
        for mode in ("turn_roaming_on", "turn_roaming_off"):
            recipe = world.Recipe((info, ("set_user_location", dict(abroad=True)),
                                   ("disable_roaming", binding), (mode, {}),
                                   ("simulate_network_search", {})),
                                  (sim.GOAL, dict(expected_status=True), True))
            mock = world.Mock(library, recipe, binding)
            mock.ask()
            mock.apply(ALLOW)
            previous = mock.copy()
            mock.apply(SEARCH)
            self.assertEqual(mock.state(), previous.state())
