"""Synthetic all-configurations audit and optional SDK rehearsal on original training only."""
from itertools import product
import os
from pathlib import Path
import unittest

from ..outcome import protocol as p
from . import policy as q


def synthetic(arm, away, active):
    flags = set(active)
    host = q.Dialogue(arm, dict(learn=["B", "N"], global_choice="N"))
    sequence = []

    def net():
        mode = 0 if p.AIR in flags else q.LOW if p.FAST in flags else q.HIGH
        return mode+int(p.AIR in flags)+2*int(p.DATA in flags)+4*int(p.AWAY in flags)

    def bar():
        status = q.LINK*int(p.NORMAL in flags)
        if p.AIR in flags:
            return status+q.AIR
        status += q.LOW if p.FAST in flags else q.HIGH
        if p.DATA in flags:
            return status+q.OFF
        return status+q.DATA+q.SAVER*int(p.UNSAVE in flags)

    while host.pending is not None:
        raw = host.pending % q.ATTACH
        if raw in p.DEVICES:
            if raw not in flags:
                raise AssertionError("no unnecessary changes")
            flags.remove(raw)
            sequence.append(raw)
            answer = bar() if host.pending >= q.ATTACH else 0
        else:
            answer = {p.BIND: 0, p.LOCATION: away, p.DETAILS: 2, p.NETWORK: net(), q.BAR: bar(),
                      p.MODE: int(p.FAST in flags), p.SAVER: int(p.UNSAVE in flags),
                      p.LINK: int(p.NORMAL in flags), p.REPORT: 2}[raw]
        host.advance(answer)
    return sequence, host.costs


class Checks(unittest.TestCase):
    def test_all_inputs(self):
        for bits in product(range(2), repeat=7):
            away = bits[-1]
            active = [k for k, b in zip(p.DEVICES, bits[:-1], strict=True) if b]
            expected = [k for k in active if k != p.AWAY or away]
            observations = {}
            for k in q.ARMS:
                actions, cost = synthetic(k, away, active)
                self.assertEqual(actions, expected)
                observations[k] = cost
            early = bool(set(expected).intersection(q.EARLY))
            self.assertEqual(observations["N"]["reads"], 2-int(early))
            self.assertEqual(observations["N"]["attached"], int(early))
            self.assertEqual(observations["B"]["reads"], 1+away)
            self.assertEqual(observations["M"]["reads"], 3-int(early))
            self.assertEqual(observations["P"]["reads"], 2)
            self.assertEqual(observations["P"]["attached"], 0)
            self.assertEqual(observations["H"]["reads"], 1+away*int(not early))
            self.assertEqual(observations["learn"], observations["H"])
            self.assertEqual(observations["limited"]["attached"], 0)
            self.assertEqual(observations["limited"]["bars"], 0)

    def test_selection(self):
        def row(winner):
            return {k: dict(same=1, passed=1, attached=0, bars=0, reads=1 if k == winner else 2)
                    for k in q.CANDIDATES}
        sample = [(0, row("B")), (1, row("N"))]
        self.assertEqual(q.fit(sample), dict(learn=["B", "N"], global_choice="N"))
        self.assertEqual(q.fit(sample[:1])["learn"], ["B", "B"])
        sample[0][1]["B"]["same"] = 0
        self.assertEqual(q.fit(sample)["learn"], ["N", "N"])

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1" and os.environ.get("HEPTA_MMS_TEST_REPO"),
                         "opt-in public SDK on one training example")
    def test_rehearsal(self):
        import asyncio
        from host.native_cell.exercise import offline
        from ..observation.fixture import Fixtures, reason
        from .service import fixture, Service, evaluate, normalized
        from .runner import direct, approved
        repo = Path(os.environ["HEPTA_MMS_TEST_REPO"])
        data = Fixtures(repo, "train")
        tariff = fixture(repo, data)
        item = next(t for t in data.items if data.reasons[reason(t)] == 2 and data.label(t) == 3)
        _, site = data.sample(item)
        teacher = Service(site, tariff, "D", None)
        direct(teacher, "D", None)

        async def run():
            for name in q.DIRECT:
                expected = Service(site, tariff, name, None)
                host = direct(expected, name, None)
                trial = Service(site, tariff, name, None)
                actual, sdk = await approved(trial, name, None)
                self.assertEqual(host.history, actual.history)
                self.assertTrue(normalized(trial) == normalized(expected))
                self.assertEqual(sdk["entered"], host.costs["entered"])
                score = evaluate(trial, item, teacher)
                self.assertEqual(score["same"], 1)
                self.assertEqual(score["passed"], 1)
                site.unchanged()
        with offline():
            asyncio.run(run())
