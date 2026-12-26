import asyncio
import os
from pathlib import Path
import unittest

from prefix import Q
from host.native_cell.exercise import offline
from .panel import TEACHERS, select, schedule
from .run import experiment
from .wire import ARMS, History, counts


def examples():
    return {teacher: [(1,)]*14 for teacher in TEACHERS}


class Basics(unittest.TestCase):
    def test_matched(self):
        data = examples()
        data["o4"] = [(2,), (1, 1), ()]*6
        x, chosen = select(data)
        self.assertEqual(x, 4)
        for tag in (*TEACHERS, "equal"):
            self.assertEqual(len(chosen[tag]), 12)
            self.assertEqual(sum(len(w)+1 for _, w in chosen[tag]), 24)
        self.assertEqual(len(chosen["pool"]), 36)

    def test_order(self):
        for n in (17, 38):
            seen = []
            for r in range(3):
                rota = list(schedule(n, r))
                self.assertEqual(sum(t == "switch" for _, _, t in rota), 4)
                seen.extend((i, k) for i, k, _ in rota)
            self.assertEqual(len(set(seen)), len(seen))
            self.assertEqual(len(seen), 3*n)

    def test_windows(self):
        short = History("four", counts([]), None)
        total = History("all", counts([]), None)
        for h in (short, total):
            h.add([(1,)], True)
            for _ in range(4):
                h.add([()], False)
            self.assertEqual(h.predict(True), [Q//2]*5)
        self.assertLess(short.predict(False)[0], total.predict(False)[0])


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class Toy(unittest.TestCase):
    def test_delivery(self):
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        _, trained = select(examples())
        held = {teacher: [((1,),), ((2, 1), ()), ()] for teacher in TEACHERS}
        with offline():
            out = asyncio.run(experiment("airline", worker, {}, trained, held))
        self.assertEqual(out["sdk"]["trials"], 6)
        self.assertEqual(out["sdk"]["skipped"], 3)
        for arm in ARMS:
            row = out["arms"][arm]
            self.assertEqual(row["ipc"]["serve"]["n"], 6)
            self.assertEqual(row["ipc"]["repeat"]["n"], 6)
            self.assertEqual(row["ipc"]["retired"]["n"], 1)
            self.assertEqual(row["groups"]["all"]["receipts"], 42)
            self.assertLess(row["application_B"], row["full_B"])
