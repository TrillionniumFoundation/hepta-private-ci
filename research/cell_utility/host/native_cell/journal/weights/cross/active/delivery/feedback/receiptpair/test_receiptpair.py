from io import BytesIO
from itertools import product
import os
from pathlib import Path
import unittest

from ..drift.panel import TEACHERS
from ..solo.codec import receipt
from .codec import (ARMS, CASES, DOMAINS, ORDERS, RESET, RETIRE, STOP, grant_fields, grant_packet,
                    hello, open_route, read_summary, summary)
from .verifier import Independent


class Codec(unittest.TestCase):
    def test_setup(self):
        messages = set()
        for config in product(DOMAINS, CASES, ARMS, range(4), (False, True)):
            wire = hello(*config)
            self.assertEqual(open_route(wire[0]), config)
            messages.add(wire)
        self.assertEqual(len(messages), 128)
        grant = ["01"*32, "02"*32, "03"*32]
        data = grant_packet(grant, 1)
        self.assertEqual(grant_fields(data[1:], 1), grant)
        with self.assertRaises(ValueError):
            grant_fields(data[1:], 3)

    def test_summary(self):
        for k in ARMS:
            codes = set()
            if k in ("R", "X"):
                choices = [(m, flag) for flag in range(3) for m in ORDERS]
                if k == "X":
                    choices.append((9, 3))
            else:
                choices = [(31 if k == "A" else 11, 3)]
            for count, (m, flag) in product(range(1, 65), choices):
                packet = summary(k, count, m, flag)
                self.assertNotIn(packet[:1], (RESET, RETIRE, STOP))
                self.assertNotIn(packet, codes)
                codes.add(packet)
                data = BytesIO(packet[1:]+b"!")
                self.assertEqual(read_summary(data, k, packet[0]), (count, m, flag))
                self.assertEqual(data.read(), b"!")
                self.assertEqual(len(packet), 1+int(k in ("R", "X") and flag != 0))
            ordered = sorted(codes)
            self.assertFalse(any(y.startswith(x) for x, y in zip(ordered, ordered[1:])))

    def test_inconsistent(self):
        ack = receipt("Fc", 1, 31, 0, 1, [0])
        with self.assertRaises(ValueError):
            Independent("K", "R").event(BytesIO(ack), summary("R", 1, 11, 0), False)
        review = Independent("K", "R")
        review.event(BytesIO(ack), summary("R", 1, 31, 0), False)
        self.assertEqual(review.n, 1)
        with self.assertRaises(ValueError):
            read_summary(BytesIO(b""), "X", 128)


@unittest.skipUnless(Path(os.getenv("HEPTA_CELL_BIN", "")).is_file(), "requires isolated SDK and worker")
class SDK(unittest.TestCase):
    def test_scopes(self):
        import asyncio
        from tempfile import gettempdir
        from host.native_cell.exercise import offline
        from .run import experiment, ledger
        gettempdir()
        worker = os.environ["HEPTA_CELL_BIN"]
        feed = {t: {(i, r): ((), (1, 2, 1), (1,)*i) for i in range(3) for r in range(1, 4)}
                for t in TEACHERS}
        for case in CASES:
            grouped = ledger()
            with offline():
                asyncio.run(experiment("airline", worker, feed, grouped, case, 3))
            traffic = grouped["traffic"]
            self.assertEqual(traffic["R"]["grant"]["n"], 1)
            self.assertEqual(traffic["X"]["grant"]["n"], 3)
            routes = [v["routes"] for v in grouped["services"].values()]
            self.assertEqual(routes[0], routes[1])
            self.assertEqual(routes[1], routes[2])
            self.assertEqual(routes[0]["X"]["learned"], 2)
            for k in ARMS:
                self.assertEqual(traffic[k]["no_previous"]["n"], 2)
                self.assertEqual(traffic[k]["outside_scope"]["n"], 1)
                self.assertEqual(traffic[k]["minimal"]["sent"]-traffic[k]["first"]["received"],
                                 27+(21 if k == "X" else 0))
                self.assertEqual(traffic[k]["full"]["sent"], 54+traffic[k]["first"]["sent"]
                                 +traffic[k]["first"]["received"])
            single = ledger()
            with offline():
                asyncio.run(experiment("airline", worker, feed, single, case, 1))
            self.assertEqual(next(iter(single["services"].values()))["routes"], routes[1])
