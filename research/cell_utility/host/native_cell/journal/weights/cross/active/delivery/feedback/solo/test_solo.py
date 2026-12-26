from io import BytesIO
from itertools import product
import os
from pathlib import Path
import unittest

from ..allocation.policy import RULES, values
from ..insertion.model import payload, rows
from .codec import (CONTEXT, FAIL, ROUTES, SELF, context, extract, packet, receipt, stamp,
                    state_for, unpack_packet)
from .engine import Choice
from .verifier import Review, WITHDRAW


def sweep():
    requests, self_replies, compact_replies = set(), set(), set()
    for seq, size, status in product(range(1, 121), range(64), range(4)):
        head = packet("Xs", seq, bytes(size), status)[:2]
        assert head[0] < 128 and unpack_packet("Xs", head) == (seq, size, status)
        requests.add(head)
        if status == 3:
            static = packet("D", seq, bytes(size), status)[:2]
            assert static[0] < 128 and unpack_packet("D", static) == (seq, size, status)
    for seq, mode, status, repeat in product(range(1, 121), range(32), range(4), range(2)):
        expected = (seq, mode, status, repeat, [0])
        for k in ("Xs", "Xc"):
            ack = stamp(k, seq, mode, status, repeat)
            assert ack[:1] != FAIL and extract(BytesIO(ack), k, 1, context(k, mode, status)) == expected
            (self_replies if k in SELF else compact_replies).add(ack)
    return len(requests), len(self_replies), len(compact_replies)


class Proof(unittest.TestCase):
    def test_complete(self):
        self.assertEqual(sweep(), (30720, 30720, 240))

    def test_distinct_status(self):
        for seq, mode in product(range(1, 121), range(32)):
            for k in ("Xs", "Xc"):
                stamps = {stamp(k, seq, mode, flag, 0) for flag in range(4)}
                self.assertEqual(len(stamps), 1 if k in CONTEXT else 4)
        with self.assertRaises(ValueError):
            extract(BytesIO(b"\x00"), "Fc", 1)
        for k in ROUTES:
            self.assertEqual(extract(BytesIO(FAIL), k, 1), FAIL)

    def test_framing(self):
        for k in ROUTES:
            mode = RULES.get(k, 9)
            status = state_for(k, 120, False)
            for n in range(1, 65):
                symbols = [i % 3 for i in range(n-1)]+[0]
                raw = receipt(k, 120, mode, status, 1, symbols)
                stream = BytesIO(raw+b"@")
                self.assertEqual(extract(stream, k, n, context(k, mode, status)),
                                 (120, mode, status, 1, symbols))
                self.assertEqual(stream.read(), b"@")
                with self.assertRaises(ValueError):
                    extract(BytesIO(raw[:-1]), k, n, context(k, mode, status))

    def test_recalculation(self):
        for k in ROUTES:
            r = Review(k)
            c = Choice(k)
            for n in range(1, 10):
                if n == 6 and k.startswith("X"):
                    r.handle(BytesIO(), WITHDRAW, n-1, True)
                    c.retire()
                records = ((), (1, 2, 1), (2,)*n)
                mode, flag = c.mask(), state_for(k, n, c.retired)
                symbols = [v for _, v in rows(records)]
                data = payload(records, values(mode))[0]
                raw = packet(k, n, data, flag)+receipt(k, n, mode, flag, int(n == 1), symbols)
                r.handle(BytesIO(raw), 0, len(symbols), True)
                c.accept(n, records, flag)
                self.assertEqual(r.mask(), c.mask())
            if k.startswith("X"):
                self.assertEqual((c.learned, c.mask()), (2, RULES["D"]))

    def test_reject_inconsistent_request(self):
        for k in ROUTES:
            verifier = Review(k)
            mode = verifier.mask()
            flag = state_for(k, 1, False)
            ack = receipt(k, 1, mode, flag, 1, [0])
            with self.assertRaises(ValueError):
                verifier.handle(BytesIO(packet(k, 1, b"", flag)+ack), 0, 1, True)
            self.assertEqual(verifier.n, 0)


@unittest.skipUnless(Path(os.getenv("HEPTA_CELL_BIN", "")).is_file(), "requires isolated SDK and worker")
class SDK(unittest.TestCase):
    def test_independent(self):
        import asyncio
        from tempfile import gettempdir
        from host.native_cell.exercise import offline
        from .run import experiment, ledger
        gettempdir()
        feed = {(i, r): ((), (1, 2, 1), (1,)*i) for i in range(3) for r in range(1, 4)}
        traffic, worker = ledger(), os.environ["HEPTA_CELL_BIN"]
        with offline():
            session = asyncio.run(experiment("airline", worker, feed, traffic))
        for k in ROUTES:
            states = session["routes"][k]
            self.assertEqual(states["learned"], 2 if k.startswith("X") else 0 if k in RULES else 9)
            self.assertEqual(traffic[k]["first"]["n"], 9)
            self.assertEqual(traffic[k]["lost_retry"]["n"], 1)
            self.assertEqual(traffic[k]["repeat"]["n"], 8)
            self.assertEqual(traffic[k]["conflict"]["n"], 1)
            if k.startswith("X"):
                self.assertEqual(set(states["states"]), set("0123"))
        for s, c in zip(SELF, CONTEXT):
            self.assertEqual(session["routes"][s], session["routes"][c])
            self.assertEqual(traffic[s]["first"]["received"]-traffic[c]["first"]["received"], 9)
            self.assertEqual(traffic[s]["minimal"]["sent"], traffic[c]["minimal"]["sent"])
            self.assertEqual(traffic[s]["full"]["sent"]-traffic[c]["full"]["sent"], 9)
