"""Synthetic proposals for a version-only change, a changed diagnosis, and a duplicate."""
import asyncio
from io import BytesIO
import os
from types import SimpleNamespace
import unittest
import numpy as np

from host.native_cell.exercise import offline
from ....learn import initial
from ...bridge import reader
from ...reserve.train import Independent
from .recover import recover
from .train import local


class Fixture:
    def __init__(self, mutable):
        self.written = []
        self.mutable = mutable

    def ask(self):
        bit = bool(self.written) and self.mutable
        return SimpleNamespace(bits=[bit]+[False]*7, count=6, abroad=True, preference=False)

    def change(self, slot):
        self.written.append(slot)

    def verify(self):
        pass


class Resume(unittest.TestCase):
    def test_no_input_pipe(self):
        x = np.vstack([np.zeros(8, bool), np.eye(8, dtype=bool), np.zeros((32, 8), bool)])
        ok = SimpleNamespace(reported=True, success=True, final=None)
        from ..... import fit
        service = SimpleNamespace(ask=lambda i: x[i], execute=lambda i, a: ok,
                                  routine=lambda i: (x[i], fit.hand(x[i]), ok))
        node = Independent(service, range(41), None, BytesIO())
        local(node)
        self.assertEqual(node.lengths, [9, 32])
        self.assertEqual(node.stats["sent"], 22)
        self.assertEqual(node.stats["received"], 0)

    @unittest.skipUnless(os.environ.get("HEPTA_MMS_SDK") == "1", "opt-in local SDK")
    def test_renew(self):
        binary = os.environ["HEPTA_MMS_BIN"]
        fixed = initial()
        fixed[:, :] = False
        fixed[:, 0] = True
        fixed[0, 0] = False
        fixed[0, 10] = True
        async def run():
            for moment, mutable in (("expired", True), ("after_one", True), ("after_one", False)):
                fixture = Fixture(mutable)
                with reader(binary, []) as host:
                    host.allow_mock_mms((fixed, fixed, fixed))
                    first, last, writes, same, repeat = await recover(host, fixture, "A", moment)
                self.assertEqual(writes, fixture.written)
                self.assertEqual(first.stats["writes"], int(moment == "after_one"))
                self.assertEqual(same, moment == "expired")
                self.assertEqual(repeat, int(not mutable))
                self.assertEqual(writes, [0, 9] if mutable else [0])
                self.assertEqual(last.stats["completed"], int(mutable))
        with offline():
            asyncio.run(run())
