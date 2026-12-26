from io import BytesIO
from itertools import product
import unittest

from .client import Agree
from .replay import interruptions
from .wire import MODES, program, described, parse


class Exact(unittest.TestCase):
    def test_wire(self):
        for n in range(1, 6):
            for ranks in product(range(7), repeat=n):
                methods = tuple((13-i) for i in range(n))
                raw, extra, count = described(methods, True, ranks)
                self.assertEqual(len(extra), (count+3)//4)
                source = BytesIO(raw+extra+b"trailing")
                self.assertEqual(parse(source.read(1), source.read), (methods, True, ranks))
                self.assertEqual(source.read(), b"trailing")

    def test_decisions(self):
        with program(tuple(str(i) for i in range(13))) as link:
            for mode in MODES:
                client = Agree(link.branch(8, mode))
                client.begin()
                self.assertEqual(client.announce((1,)), ((1,), (1,)))
                client.respond((5,))
                self.assertEqual(client.announce((1,)), ((5,), (5,)))
                client.respond((6,))
                client.end()
                row = client.finish()
                self.assertEqual(row["forced"], int(mode == "preflush"))
                self.assertEqual(row["delivered"], 1+int(mode == "preflush"))
                self.assertEqual(row["live_wrong"], row["actual_wrong"])
                self.assertEqual(row["bytes"].get("extra", 0), int(mode != "preflush"))

    def test_multi(self):
        with program(tuple(str(i) for i in range(13))) as link:
            for mode in MODES:
                client = Agree(link.branch(4, mode))
                for i in range(9):
                    client.begin()
                    for k in range(1, 7):
                        methods = tuple((i+2*m) % 14 for m in range(21))
                        local, received = client.announce(methods)
                        self.assertEqual(local, received)
                        client.respond(tuple((k+1+m) % 7 for m in range(21)))
                    client.end()
                row = client.finish()
                self.assertEqual(row["events"], 9*6*21)
                self.assertFalse(row["changed"])

    def test_faults(self):
        out = interruptions()
        self.assertEqual(out["preview"]["status"], "preview_unconfirmed")
        self.assertEqual(out["before"], out["after"])
        self.assertEqual(out["before"]["status"], "delivery_unconfirmed")
        self.assertEqual(out["before"]["observed"], 3)
        self.assertEqual(out["before"]["confirmed"], 2)
        self.assertEqual(out["finish"]["status"], "end_unconfirmed")
        self.assertEqual(out["finish"]["confirmed"], 3)
        self.assertEqual(out["none"]["status"], "complete")
        self.assertTrue(all(r["refused"] == 3 for r in out.values()))
