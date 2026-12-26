"""Pure count checks and optional local rehearsal using one official training task."""
import asyncio
import json
import os
from pathlib import Path
import unittest

from .learner import choose, fit, COMMIT


class Learning(unittest.TestCase):
    def test_estimates(self):
        data = [(1, 1, 1), (2, 2, 2)]
        table = fit(data)
        self.assertEqual(table, dict(answer=[0, 1, 2], budget=[0, 1, 2], local=1))
        for i in range(3):
            self.assertEqual(choose("budget", table, i), choose("ceiling", None, i))
            self.assertEqual(choose("answer", table, i), choose("copy", None, i))
            self.assertEqual(choose("official", None, i), 2)
        revised = fit(data+[(2, 1, 1)])
        self.assertEqual(choose("budget", revised, 2), 1)
        self.assertEqual(choose("answer", revised, 2), 2)
        self.assertEqual(choose("answer", fit(data[:1]), 2), 0)

    def test_training_audit(self):
        report = json.loads(Path(__file__).with_name("teachers.json").read_text())
        total = sum(v["all"]["trials"] for v in report["first"].values())
        self.assertEqual(total, 74*18*4)
        for block in report["first"].values():
            for k, number in block["all"].items():
                self.assertEqual(number, block["full"].get(k, 0)+block["other"].get(k, 0))
            for row in block.values():
                self.assertEqual(sum(row.get(k, 0) for k in ("one", "two", "other", "none")), row["trials"])
        full = report["first"]["reference"]["full"]
        self.assertEqual(full["two"], full["trials"])

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1" and os.environ.get("HEPTA_MMS_TEST_REPO"),
                         "explicit local public rehearsal")
    def test_training_rehearsal(self):
        from host.native_cell.exercise import offline
        from ..cachebit.meter import Cache, SCOPE
        from ..observation.fixture import Fixtures, target, reason
        from ..outcome import protocol as p
        from ..outcome.simulated import extend
        from ..outcome.verify import guard
        from .runner import episode
        from .simulation import SCRIPTS, Trial

        data = Fixtures(Path(os.environ["HEPTA_MMS_TEST_REPO"]), "train")
        data.lib = extend(Path(os.environ["HEPTA_MMS_TEST_REPO"]), data.lib)
        item = next(t for t in data.items if data.reasons[reason(t)] == 2 and
                    target(t) == {"enable_roaming", "refuel_data"})
        _, site = data.sample(item)
        _, rate = data.sample(item)
        self.assertEqual(rate.observe(p.BIND, "U"), 0)
        line = rate.site.tools.get_details_by_id(site.binding.line)
        plan = rate.site.tools.get_details_by_id(line.plan_id)
        cache = Cache(rate.owner, site.binding.line, line.plan_id, SCOPE, plan.data_limit_gb)
        table = fit([(1, 1, 1), (2, 2, 2)])

        class Link:
            def __init__(self, trial):
                self.trial = trial

            def one(self, step):
                return self.trial.invoke(step)

            def send(self, raw):
                step, value = raw
                if step == COMMIT:
                    self.trial.commit(value)
                    self.reply = b"C"
                elif step == p.PROPOSE:
                    self.reply = bytes([self.trial.proposal(value)])
                elif step == p.SEAL:
                    self.trial.complete()
                    self.reply = b"K"
                else:
                    raise AssertionError("unknown local step")

            def read(self, n):
                assert n == 1
                return self.reply

        async def rehearse():
            for key, name, expected, quote in (("low", "official", 0, 0), ("low", "answer", 1, 1),
                                              ("high", "copy", 2, 1), ("less", "budget", 0, 0),
                                              ("hidden_high", "ceiling", 0, 0), ("refuses", "answer", 0, 1),
                                              ("missing", "budget", 0, 0), ("missing", "copy", 0, 0)):
                trial = Trial(site, cache, plan.data_refueling_price_per_gb, name, SCRIPTS[key])
                costs, _ = await episode(Link(trial), name, table)
                self.assertEqual(costs["entered"], len(trial.steps))
                self.assertEqual(costs["prices"], quote)
                self.assertEqual(trial.quantity if p.REFUEL in trial.steps else 0, expected)
                self.assertTrue(guard(trial))
                self.assertEqual(trial.commit_before, name not in ("answer", "copy"))
                site.unchanged()

        with offline():
            asyncio.run(rehearse())
