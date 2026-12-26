from io import BytesIO
from itertools import product
import os
from pathlib import Path
import unittest

from ..insertion.model import rows
from ..solo.codec import STEP, receipt
from ..solo.verifier import windows
from .codec import ARMS, CASES, implied, parse, request
from .verifier import Observer


class Codec(unittest.TestCase):
    def test_reversible(self):
        n = 0
        for s in range(1, 8):
            for prefix in product(range(3), repeat=s-1):
                observed = windows([*prefix, 0])
                states = [x for x, _ in rows(observed)]
                self.assertEqual(implied(states), observed)
                for case in CASES:
                    for label, mask, status in (("D", 9, 3), ("T", 9, 3), ("Fc", 12, 0),
                                                ("Xc", 16, 1), ("Xc", 31, 2), ("Xc", 9, 3)):
                        raw = request(case, label, 120, observed, mask, status)[0]
                        stream = BytesIO(raw+b"@")
                        given = states[:1] if case == "L" else states
                        actual = parse(stream, stream.read(1), case, label, mask, given)
                        self.assertEqual(actual, (raw, 120, status, observed))
                        self.assertEqual(stream.read(), b"@")
                        n += 1
        self.assertEqual(n, 1093*18)

    def test_range(self):
        for mask in range(32):
            for s in (1, 2, 4, 8, 32, 64):
                actual = windows([x % 3 for x in range(s-1)]+[0])
                raw = request("L", "Fc", 1, actual, mask, 0)[0]
                self.assertEqual(parse(BytesIO(raw[1:]), raw[:1], "L", "Fc", mask, [0])[3], actual)
                with self.assertRaises(ValueError):
                    parse(BytesIO(raw[1:-1]), raw[:1], "L", "Fc", mask, [0])

    def test_bad_states_and_unknown_last(self):
        for states in ([], [1], [0, 3], [0, 1, 1], [0, 2, 0, 4]):
            with self.assertRaises(ValueError):
                implied(states)
        common = [0, 1]
        options = ((1,), (1, 1), (1, 2))
        self.assertEqual(len({list(rows([w]))[1][1] for w in options}), 3)
        for item in options:
            self.assertEqual([s for s, _ in rows([item])][:2], common)
        self.assertEqual(implied(common), ((1,),))
        with self.assertRaises(ValueError):
            parse(BytesIO(), b"", "H", "Fc", 9, common)

    def test_real_transcript_required(self):
        transcript = bytes([STEP+5, 9, STEP+1, 9])
        ack = receipt("D", 1, 9, 3, 1, [1, 0])
        raw = request("H", "D", 1, ((1,),), 9, 3)[0]
        for attempted in (transcript[:2], bytes([STEP+5, 9, STEP+2, 9]), bytes([STEP+5, 9, STEP+1, 8])):
            with self.assertRaises(ValueError):
                Observer("H", "D").handle(BytesIO(attempted+raw+ack), 0, 2, True)
        ledger = Observer("H", "D")
        ledger.handle(BytesIO(transcript+raw+ack), 0, 2, True)
        self.assertEqual(ledger.n, 1)


@unittest.skipUnless(Path(os.getenv("HEPTA_CELL_BIN", "")).is_file(), "requires isolated SDK and worker")
class SDK(unittest.TestCase):
    def test_control(self):
        import asyncio
        from tempfile import gettempdir
        from host.native_cell.exercise import offline
        from .run import experiment, ledger
        gettempdir()
        worker = os.environ["HEPTA_CELL_BIN"]
        feed = {(i, r): ((), (1, 2, 1), (1,)*i) for i in range(3) for r in range(1, 4)}
        feed[0, 1] = ((),)
        billing = {}
        for case in CASES:
            traffic = ledger()
            with offline():
                run = asyncio.run(experiment("airline", worker, feed, traffic, case))
            billing[case] = run["routes"]
            checks = run["usage"]["steps"] if case != "L" else 9
            for k in ARMS:
                t = traffic[k]
                self.assertEqual(t["prepare"]["sent"], checks)
                self.assertEqual(t["prepare"]["received"], checks)
                self.assertEqual(t["lost_retry"]["n"], 1)
                self.assertEqual(t["repeat"]["n"], 8)
                self.assertEqual(t["full"]["sent"], 2*checks+18+t["first"]["sent"]+t["first"]["received"])
                self.assertEqual(t["order"]["n"], 1)
            self.assertEqual(traffic["Xc"]["expired_start"]["received"], 1)
            if case == "H":
                self.assertEqual(traffic["D"]["first"]["sent"], 9)
                self.assertEqual(traffic["Xc"]["first"]["sent"], 16)
        self.assertEqual(billing["B"], billing["L"])
        for k in ARMS:
            self.assertEqual(billing["H"][k]["costs"]["octets"], 0)
            self.assertEqual(billing["H"][k]["learned"], billing["B"][k]["learned"])
