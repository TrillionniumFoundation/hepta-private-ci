import asyncio
from itertools import combinations
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest

from .offer import ARMS, FAILURES
from .run import bounds


class Small(unittest.TestCase):
    def test_bounds(self):
        items = (-2, -1, 1, 1, 7)
        for point in bounds({str(x): items.count(x) for x in items}):
            values = list(map(sum, combinations(items, point["active"])))
            self.assertEqual((point["low"], point["high"]), (min(values), max(values)))


ENV = ("HEPTA_CELL_BIN", "HEPTA_REBIND_HEAD")


@unittest.skipUnless(all(os.environ.get(k) for k in ENV), "local native programs")
class Live(unittest.TestCase):
    def test_service_denied(self):
        from collections import Counter
        from host.native_cell.exercise import offline
        from .offer import Approval
        from .run import Visible, serve, simulator, opened, teach
        def forbidden():
            raise ValueError("an unauthorized observation started")

        paths = tuple(Path(os.environ[k]) for k in ENV)
        with offline(), TemporaryDirectory() as tmp:
            with opened(Path(tmp), *paths, "join") as host:
                current = host.compile()
                meter = Counter()
                ask = Approval("extra", forbidden, meter)
                adapter = Visible(host, current, 7, 0, token_hex(32), ask, meter)
                market = simulator((7, 1, "any"), 7)
                asyncio.run(serve(adapter, market))
                self.assertFalse(adapter.served or adapter.learned or market.actual or host.grants)
                with self.assertRaises(ValueError):
                    asyncio.run(teach(host, None, current, (7, 1, "any"), 63, {}))

    def test_one_matched_fixture(self):
        from host.native_cell.exercise import offline
        from .run import primary, panel, WORLDS, answer, select
        plans = primary()
        # Select one previously known fixture just for exercising the failure controls.
        toy = next(h for h in WORLDS if select(
            "wait", plans[0], [(x, answer(h, x)) for x in plans[0].inputs[:3]])[0] is not None)
        paths = tuple(Path(os.environ[k]) for k in ENV)
        with offline(), TemporaryDirectory() as tmp:
            out = asyncio.run(panel(tmp, paths, plans, (toy,)))
        self.assertEqual(set(out["arms"]), set(ARMS))
        for arm in FAILURES:
            block = out["arms"][arm]["1"]
            self.assertEqual(block["feedback"]["feedback_n"], 3)
            self.assertEqual(block["candidates"]["served"], 1)
            self.assertEqual(block["candidates"].get("restored", 0), int(arm in ("cancel", "expiry")))
        self.assertEqual(out["arms"]["wait"]["1"]["feedback"]["feedback_n"], 4)


if __name__ == "__main__":
    unittest.main()
