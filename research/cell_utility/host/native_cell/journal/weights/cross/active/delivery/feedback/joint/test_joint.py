import asyncio
from io import BytesIO
from itertools import product
import os
from pathlib import Path
from tempfile import gettempdir
import unittest

from host.native_cell.exercise import offline
from .codec import (CONTROL, ERROR, PENDING, UPDATE, consent, read_reply, read_request,
                    receipt, request, update)
from .engine import History
from .run import experiment


class Messages(unittest.TestCase):
    def test_range(self):
        for joint in (True, False):
            cases = range(4) if joint else (PENDING,)
            for i, n, status, seq in product(range(8), (1, 32), cases, range(1, 121)):
                size = 0 if n == 1 else 63
                raw = request(i, seq, n, bytes(size), status, joint)
                self.assertLess(raw[0], UPDATE >> 8)
                stream = BytesIO(raw+CONTROL)
                self.assertEqual(read_request(stream, joint), (i, seq, n, bytes(size), status))
                self.assertIsNone(read_request(stream, joint))
            with self.assertRaises(ValueError):
                request(0, 121, 1, b"", next(iter(cases)), joint)

    def test_disjoint(self):
        for joint in (True, False):
            cases = range(4) if joint else (PENDING,)
            for i, seq, status, repeat in product(range(8), range(1, 121), cases, range(2)):
                m = 31 if seq % 2 == 0 else 0
                y = [2]*63+[0] if seq == 120 else [0]
                wire = receipt(i, seq, m, y, status, repeat, joint)
                self.assertLess(wire[0], UPDATE >> 8)
                stream = BytesIO(wire+ERROR)
                self.assertEqual(read_reply(stream, joint), (i, seq, m, y, status, repeat))
                self.assertEqual(read_reply(stream, joint), ERROR)
                self.assertFalse(stream.read())
        observed = set()
        for i, seq, status in product(range(4, 8), range(1, 121), range(4)):
            raw = update(i, seq, status)
            self.assertLess(raw[0], CONTROL[0])
            self.assertEqual(read_request(BytesIO(raw), False), (i, seq, status))
            for first in range(2):
                reply = update(i, seq, status, first)
                self.assertNotEqual(reply[:1], ERROR)
                self.assertEqual(read_reply(BytesIO(reply), False), (i, seq, status, first))
                observed.add(reply)
        self.assertEqual(len(observed), 3840)

    def test_wrong_receipt_cannot_update(self):
        h = History()
        with self.assertRaises(ValueError):
            h.apply(1, ((),), {i: 1 for i in range(4, 8)})
        self.assertFalse(h.work)
        self.assertEqual(h.masks()[4:], [9]*4)
        for seq in range(1, 4):
            h.apply(seq, ((),), {i: consent(i, seq, False) for i in range(4, 8)})
        self.assertEqual(h.work["deny"], 2)
        self.assertEqual(h.work["missing"], 2)
        h.retire()
        self.assertEqual(h.masks()[-1], 9)


@unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "native executable")
class PublicToy(unittest.TestCase):
    def test_receipts(self):
        gettempdir()
        worker = Path(os.environ["HEPTA_CELL_BIN"])
        held = {(i, r): ((), (1, 2, 1), (1,)*i) for r in (1, 2, 3) for i in range(3)}
        with offline():
            data = asyncio.run(experiment("airline", worker, held))
        self.assertEqual(data["work"], dict(batches=9, full=9, deny=6, missing=6, revoke=4))
        for mode in ("joint", "split"):
            ipc = data[mode]
            for op in ("early", "retired", "bad_permission", "bad_business", "denied"):
                self.assertEqual(ipc[op]["n"], 1)
            self.assertEqual(ipc["first/full"]["lost"], 1)
            self.assertEqual(ipc["lost_retry/full"]["n"], 1)
        self.assertNotIn("update/full", data["joint"])
        self.assertEqual(data["split"]["update/full"]["n"], 9)
