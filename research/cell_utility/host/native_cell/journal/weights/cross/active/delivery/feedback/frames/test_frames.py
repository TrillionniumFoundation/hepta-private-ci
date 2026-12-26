import asyncio
from io import BytesIO
import os
from pathlib import Path
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from prefix import Q, encoded
from ..drift.panel import TEACHERS, select
from ..drift.test_drift import examples
from ..drift.wire import ACK, HEADER, OK, DENY, History, counts
from .codec import (LIMIT, check_request, fields, greet, pack, rank, recover,
                    reply, request, split, unpack, width)
from .reader import Incremental
from .run import experiment


class Codec(unittest.TestCase):
    def test_delivery(self):
        self.assertEqual((LIMIT-1).bit_length(), 23)
        for seq in (1, 5, 120, 121, 65000):
            for index in range(10):
                for n in (1, 32, 33, 256):
                    for length in (0, 63, 64, 254):
                        for rst in range(2):
                            short = (seq <= 120 and n <= 32 and length <= 63)
                            raw = b"P"+HEADER.pack(index, seq, n, rst)+bytes(length)
                            compact = request(raw, None)
                            self.assertEqual(check_request(compact, None), raw)
                            self.assertEqual(len(compact), length+(3 if short else 12))
                            if short:
                                t = index, seq, n, rst, length
                                self.assertEqual(fields(rank(*t)), t)

    def test_receipts(self):
        short = set()
        for n in range(1, 65536):
            for signal in (OK, b"D"):
                old = signal+ACK.pack(n)
                new = reply(b"P", old)
                self.assertEqual(recover(BytesIO(new)), old)
                if n <= 120:
                    self.assertEqual(len(new), 1)
                    short.add(new)
        self.assertNotIn(reply(b"P", DENY), short)
        self.assertEqual(len(short), 240)

    def test_audit(self):
        for n in range(1, 9):
            seen = set()
            for k in range(3**n):
                raw = k.to_bytes(width(n), "big")
                values = unpack(BytesIO(raw), n)
                self.assertEqual(pack(values), raw)
                seen.add(tuple(values))
            self.assertEqual(len(seen), 3**n)
        for q in (None, [Q//2, Q-1, Q-2, 3, 1]):
            for symbols in ([0], [0, 1, 2, 0, 0], [1]*64+[0]):
                old = encoded([300, q, symbols])
                self.assertEqual(recover(BytesIO(reply(b"V", old))), old)
            with self.assertRaises(ValueError):
                reply(b"V", encoded([300, q, [0, 1]]))

    def test_lossless_config(self):
        values = [str(i)*64 for i in range(7)]
        example = dict(approved=True, purpose="toy", domain="test", name=2, path="/tmp/u/2",
                       worker="/tmp/app", shadow=values[:3], feedback=values[3:6],
                       update_approved=True, model=[[values[5], values[4], 13, values[6], 2], [3]*5])
        common = split(example)
        self.assertEqual(check_request(greet(common), None), common)
        msg = b"I"+encoded(example)
        self.assertEqual(check_request(request(msg, common), common), msg)
        example["worker"] = "different"
        with self.assertRaises(ValueError):
            request(b"I"+encoded(example), common)

    def test_expiration(self):
        old = History("four", counts([]), None)
        new = Incremental("four", counts([]), None)
        for i in range(12):
            for reader in (old, new):
                reader.add([(1,)] if i % 2 else [()], i in (0, 7))
            self.assertEqual(old.predict(False), new.predict(False))
        self.assertEqual(new.events["evicted"], 4)
        self.assertEqual(new.events["checked"], 12)


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class Live(unittest.TestCase):
    def test_fixture(self):
        gettempdir()
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        _, trained = select(examples())
        held = {teacher: [((1,),), ((2, 1), ()), (), ((),), ((2,),), ((1, 2),)] for teacher in TEACHERS}
        with offline():
            result = asyncio.run(experiment("retail", worker, trained, held))
        self.assertEqual(result["sdk"]["trials"], 15)
        self.assertEqual(result["paired_messages"], 10*(3+3*15))
        for name, row in result["arms"].items():
            self.assertEqual(row["short"]["serve"]["received"], 15)
            self.assertEqual(row["old"]["serve"]["received"], 7*15)
            if name in ("blend", "four"):
                self.assertEqual(row["short_reader"]["evicted"], 3)
