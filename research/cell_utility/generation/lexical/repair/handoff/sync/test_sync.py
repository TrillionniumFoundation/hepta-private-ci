"""Synthetic roundtrip checks, a one-sided finish and an independent price check."""
from io import BytesIO
from types import SimpleNamespace
import unittest
import numpy as np

from ..learn import initial, learn
from ..service import Result
from ... import fit
from .codec import send, receive
from .stream import run
from .relay import exchange
from .prices import prices


class Codec(unittest.TestCase):
    def test_delta(self):
        rng = np.random.default_rng(25)
        for width in range(1, 19):
            for _ in range(12):
                base = initial()
                live = initial()
                for i in range(9):
                    perm = rng.permutation(18)
                    m = int(rng.integers(1, width+1))
                    base[i, perm[m:]] = False
                    live[i, perm[rng.integers(1, m+1):]] = False
                bits = sum(int(r.sum()) for r in base if r.sum() > 1)
                for mode in ("D", "F"):
                    buf = BytesIO()
                    n = send(buf, mode, base, live, True)
                    expected = 21 if mode == "F" else (0 if np.array_equal(base, live)
                                                       else (bits+7)//8)
                    self.assertEqual(n, 1+expected)
                    buf.seek(0)
                    restored, done, size = receive(buf, mode, base)
                    self.assertTrue(done)
                    self.assertEqual(size, n)
                    np.testing.assert_array_equal(restored, live)
                    self.assertEqual(buf.read(), b"")

    def test_solo(self):
        for mode in ("F", "D"):
            base = initial()
            left, right = initial(), initial()
            left[:, 3:8] = False
            right[:, 6:] = False
            both = left & right
            final = both.copy()
            final[:, 1:] = False
            for i in (0, 1):
                pair = [SimpleNamespace(stdin=BytesIO(), stdout=BytesIO()) for _ in range(2)]
                send(pair[i].stdout, mode, base, left, True)
                send(pair[1-i].stdout, mode, base, right, False)
                send(pair[1-i].stdout, mode, both, final, True)
                for p in pair:
                    p.stdout.seek(0)
                bill, _, merged = exchange(pair, mode)
                np.testing.assert_array_equal(final, merged)
                self.assertEqual(bill["bytes"], sum(p.stdin.tell()+p.stdout.tell() for p in pair))
                self.assertEqual(bill["headers"], 6)
                self.assertEqual(bill["new"], 153)
                self.assertEqual(bill["duplicate"], 18)
                for side, original in ((i, left), (1-i, right)):
                    wire = pair[side].stdin
                    wire.seek(0)
                    got, last, _ = receive(wire, mode, original)
                    np.testing.assert_array_equal(got, both)
                    self.assertEqual(last, side != i)
                    if side == i:
                        got, last, _ = receive(wire, mode, both)
                        np.testing.assert_array_equal(got, final)
                        self.assertTrue(last)
                    self.assertEqual(wire.read(), b"")

    def test_evidence(self):
        bits = np.zeros(8, bool)
        action = fit.hand(bits)
        mock = SimpleNamespace(
            ask=lambda i: bits,
            execute=lambda i, a: Result(i > 0, i > 0, None),
            routine=lambda i: (bits, action, Result(True, True, None)))
        for mode in ("F", "D"):
            base = initial()
            after = learn(base, bits, action, True)
            wire = BytesIO()
            send(wire, mode, after, after, True)
            wire.seek(0)
            row, stages, _, _ = run(mock, range(4), "E", 1, mode, wire, BytesIO())
            # The unsuccessful first service cannot trigger a barrier.
            self.assertEqual(stages, [2, 2])
            self.assertEqual((row["teacher"], row["student"], row["changes"]), (2, 2, 1))

    def test_prices(self):
        points = {"A": (1, 8), "B": (2, 7), "C": (3, 2), "D": (2, 9)}
        rows = {k: [dict(teacher=h, bytes=b, passed=82, drift=0, requests=733)]
                for k, (h, b) in points.items()}
        self.assertEqual(prices(rows), {"A": dict(minimum="3", maximum=None),
                                        "C": dict(minimum="0", maximum="3"), "B": "unsupported"})
