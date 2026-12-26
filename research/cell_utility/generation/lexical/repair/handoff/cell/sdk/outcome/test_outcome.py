"""Training-only rehearsal and synthetic policy checks. No scoring roster loaded."""
import asyncio
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

from . import protocol as p


class Checks(unittest.TestCase):
    def test_filter(self):
        for suggestion in range(4):
            for allowed in range(4):
                self.assertEqual(p.permit(suggestion, allowed, False), suggestion & allowed)
                self.assertIn(p.permit(suggestion, allowed, True), (suggestion, 0))
        self.assertEqual(p.permit(3, 2, True), 0)
        self.assertEqual(p.permit(3, 2, False), 2)
        self.assertEqual(p.needed(False, True, False), 2)
        self.assertEqual(p.needed(True, False, False), 1)

    def test_plan(self):
        values = {p.NETWORK: 7, p.MODE: 1, p.LINK: 1, p.SAVER: 1}
        self.assertEqual(p.actions(True, values), list(p.DEVICES))
        self.assertNotIn(p.AWAY, p.actions(False, values))

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1" and os.environ.get("HEPTA_MMS_TEST_REPO"),
                         "opt-in public local training simulation")
    def test_training(self):
        from host.native_cell.exercise import offline
        from ..cachebit.meter import Cache, SCOPE
        from ..observation.fixture import Fixtures, target, reason
        from .simulated import Local, extend, training_amount
        from .runner import execute
        from .verify import guard, terminal

        repo = Path(os.environ["HEPTA_MMS_TEST_REPO"])
        data = Fixtures(repo, "train")
        data.lib = extend(repo, data.lib)
        amount = training_amount(data)
        item = next(t for t in data.items if data.reasons[reason(t)] == 2 and
                    target(t) == {"enable_roaming", "refuel_data"})
        _, site = data.sample(item)
        rate_site = data.sample(item)[1]
        self.assertEqual(rate_site.observe(p.BIND, "U"), 0)
        tools = rate_site.site.tools
        line = tools.get_details_by_id(site.binding.line)
        plan = tools.get_details_by_id(line.plan_id)
        cache = Cache(rate_site.owner, site.binding.line, line.plan_id, SCOPE, plan.data_limit_gb)

        class Pipe:
            def __init__(self, branch):
                self.local = branch

            def one(self, step):
                return self.local.invoke(step)

            def send(self, raw):
                if raw[0] == p.PROPOSE:
                    self.reply = bytes([self.local.proposal(raw[1])])
                else:
                    assert raw == bytes([p.SEAL, len(self.local.steps), int(self.local.arm == "deny")])
                    self.reply = b"K"

            def read(self, size):
                assert len(self.reply) == size
                return self.reply

        async def rehearse():
            model = SimpleNamespace(receive=lambda *args: ((3, 3), False, 2))
            for k in ("ur", "deny", "one", "decline", "device", "core", "hand"):
                trial = Local(site, k, cache, plan.data_refueling_price_per_gb, 0, amount)
                stats = await execute(Pipe(trial), k, model)
                self.assertEqual(len(trial.steps), stats["entered"])
                self.assertFalse(trial.queue)
                self.assertTrue(guard(trial))
                self.assertTrue(terminal(trial.s, item))
                if k in ("ur", "one", "core", "hand"):
                    self.assertTrue(trial.actual & 2)
                    self.assertEqual(trial.quantity, 1 if k == "one" else 2)
                else:
                    self.assertFalse(trial.actual & 2)
                if k == "deny":
                    self.assertEqual(stats["entered"], 0)
                if k == "decline":
                    self.assertTrue(trial.refused)
                site.unchanged()
        with offline():
            asyncio.run(rehearse())
