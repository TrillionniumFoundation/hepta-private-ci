"""Synthetic fixed proposals only. No public scoring records are used."""
import asyncio
import os
from types import SimpleNamespace
import unittest
from host.native_cell.exercise import offline
from ...learn import initial
from ..bridge import reader
from .adapter import trial


class Fixture:
    def __init__(self):
        self.trace = []

    def ask(self):
        self.trace.append("ask")
        return SimpleNamespace(bits=[False]*8, count=6, abroad=True, preference=False)

    def change(self, slot):
        self.trace.append(slot)

    def verify(self):
        self.trace.append("verify")


async def examples(binary):
    fixed = initial()
    fixed[:, :] = False
    fixed[:, 0] = True
    fixed[:2, :2] = [False, True]
    for policy in ("full", "deny_ask", "deny_first", "expired", "after_one", "uncertain"):
        site = Fixture()
        with reader(binary, []) as host:
            host.allow_mock_mms((initial(), initial(), fixed))
            if policy == "uncertain":
                host.withdraw("A")
            session = await trial(host, site, "full" if policy == "uncertain" else policy)
            yield policy, site.trace, session.stats


@unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in offline SDK 0.28.0")
class SDK(unittest.TestCase):
    def test_approval(self):
        async def exercise():
            plans = dict(full=["ask", 0, 1, 9, "verify"], deny_ask=[],
                         deny_first=["ask"], expired=["ask"], after_one=["ask", 0], uncertain=["ask"])
            async for policy, actual, stats in examples(binary):
                self.assertEqual(actual, plans[policy])
                self.assertEqual(stats["blocked"], int(policy == "expired"))
                self.assertEqual(stats["approved"], len(actual)+stats["blocked"])
        binary = os.environ["HEPTA_MMS_BIN"]
        with offline():
            asyncio.run(exercise())
