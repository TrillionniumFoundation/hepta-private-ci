from io import BytesIO
from itertools import product
import os
from pathlib import Path
import unittest

from ..barrier.codec import ARMS
from ..insertion.model import rows
from ..solo.verifier import windows
from .codec import (CASES, FIELDS, START, body, counts, header, parse, rank, read_body, read_header,
                    request, restore, short, width)


def sort_key(w, mode):
    observed = list(rows(w))
    wrong = 0 if mode is None else sum(y != (mode >> state & 1) for state, y in observed)
    return wrong, tuple(y for _, y in observed)


class Codec(unittest.TestCase):
    def test_exact_ranking(self):
        for s in range(1, 8):
            possibilities = [windows([*p, 0]) for p in product(range(3), repeat=s-1)]
            for mode in (None, *range(32)):
                ordered = sorted(possibilities, key=lambda w: sort_key(w, mode))
                for i, w in enumerate(ordered):
                    self.assertEqual(rank(w, mode), i)
                    self.assertEqual(restore(i, s, mode), w)
                if mode is not None:
                    self.assertEqual(sum(counts(mode, s, 0)), len(possibilities))

    def test_headers(self):
        self.assertEqual(len(FIELDS), 493)
        heads = set()
        for n in range(1, 121):
            for s, m in FIELDS:
                h = header("K", "Fc", n, 0, s, m)
                self.assertEqual(h, header("K", "D", n, 3, s, m))
                self.assertEqual(read_header(BytesIO(h[1:]), h[:1], "K", "Fc"), (n, 0, s, m))
                heads.add(h)
        self.assertEqual(len(heads), 59160)
        for flag in range(4):
            for s in range(1, 65):
                for case in CASES:
                    h = header(case, "Xc", 120, flag, s, width(s))
                    self.assertEqual(len(h), 2+int(case == "K" and flag != 0))
                    self.assertEqual(read_header(BytesIO(h[1:]), h[:1], case, "Xc"),
                                     (120, flag, s, width(s) if case == "K" else None))

    def test_lengths(self):
        for s in range(1, 65):
            size = 3**(s-1)
            r = short(s)
            self.assertTrue(255*r+size <= 256**width(s) < 255*(r+1)+size)
            indexes = [0, size-1, r, r-1, *START, *(x-1 for x in START)]
            for index in {i for i in indexes if 0 <= i < size}:
                for case in CASES:
                    raw = body(case, index, s)
                    given = len(raw) if case == "K" else None
                    stream = BytesIO(raw+b"\xff")
                    self.assertEqual(read_body(stream, case, s, given), index)
                    self.assertEqual(stream.read(), b"\xff")
                    if case == "C":
                        self.assertEqual(len(raw), width(s)-int(index < r))
                    if raw:
                        with self.assertRaises(ValueError):
                            read_body(BytesIO(raw[:-1]), case, s, given)
        for n in range(1, 9):
            codes = sorted(body("C", i, n) for i in range(3**(n-1)))
            self.assertFalse(any(y.startswith(x) for x, y in zip(codes, codes[1:])))

    def test_links(self):
        for case, mode in product(CASES, range(32)):
            for n in (1, 2, 7, 64):
                w = windows([i % 3 for i in range(n-1)]+[0])
                raw, _ = request(case, "Fc", 120, w, mode, 0)
                stream = BytesIO(raw[1:]+b"!")
                self.assertEqual(parse(stream, raw[:1], case, "Fc", mode), (raw, 120, 0, w))
                self.assertEqual(stream.read(), b"!")
        # With a nonuniform prior the canonical uniform optimum can waste a byte.
        self.assertEqual(len(body("C", 0, 7)), 1)
        self.assertEqual(len(body("C", 728, 7)), 2)
        self.assertEqual(len(body("K", 0, 7)), 0)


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
            checks = 9
            for k in ARMS:
                t = traffic[k]
                self.assertEqual(t["prepare"]["sent"], checks)
                self.assertEqual(t["prepare"]["received"], checks)
                self.assertEqual(t["lost_retry"]["n"], 1)
                self.assertEqual(t["repeat"]["n"], 8)
                self.assertEqual(t["full"]["sent"], 2*checks+18+t["first"]["sent"]+t["first"]["received"])
                self.assertEqual(t["order"]["n"], 1)
            self.assertEqual(traffic["Xc"]["expired_start"]["received"], 1)
            expected = traffic["Xc"]["first"]["sent"]-billing[case]["Xc"]["costs"]["octets"]
            self.assertEqual(expected, 18+7*int(case == "K"))
        for k in ARMS:
            for key in ("states", "learned"):
                self.assertEqual(billing["K"][k][key], billing["C"][k][key])
            self.assertEqual(billing["K"][k]["costs"]["errors"], billing["C"][k]["costs"]["errors"])
            self.assertLessEqual(billing["K"][k]["costs"]["octets"], billing["C"][k]["costs"]["octets"])
