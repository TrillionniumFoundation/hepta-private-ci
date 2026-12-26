import unittest
from ..direct_flight_closed.test_formula import updates
from ..direct_flight_stop.verify import separate
from .codec import encode, decode, exchange, Directory, MODES, LIMIT, INF
from .transfer import history, directories, reports


class Codec(unittest.TestCase):
    def test_sizes(self):
        book = Directory({143: {k: 0 for k in range(384)}})
        for x in (0, 255, 256, 65535, 65536, (1 << 24)-1, 1 << 24, INF-1):
            buyers = [(j*48+47, 383 | 32768, x) for j in range(12)]
            for n in (0, 1, 2, 3, 4, 7, 8, 384):
                hidden = [(143, k, x) for k in range(n)]
                for mode in MODES:
                    for b in (buyers, []):
                        _, size = exchange(3, mode, b, hidden, book, book)
                        self.assertLessEqual(size, 8+8*(n+len(b)))

    def test_limit(self):
        ctx = {t: dict.fromkeys(range(384), 1) for t in range(1, 145) if t % 12 >= 2}
        entries = [(t, k, INF-1) for t in sorted(ctx) for k in range(384)]
        book = Directory(ctx)
        self.assertEqual((len(entries), book.bits), (LIMIT, 16))
        for mode in ("absolute", "context"):
            _, size = exchange(2, mode, [], entries, book, book)
            self.assertEqual(size, 7+6*LIMIT)

    def test_stale(self):
        a, b, c = [Directory({2: {k: price}}) for k, price in ((3, 50), (4, 50), (3, 40))]
        frame = encode(2, "context", [], [(2, 3, 60)], a)
        self.assertEqual(a.bits, 0)
        self.assertEqual(decode(2, "context", frame, a)[1], [(2, 3, 60)])
        self.assertEqual(decode(2, "context", frame, b)[1], [(2, 4, 60)])
        self.assertEqual(decode(2, "context", frame, c)[1], [(2, 3, 50)])
        self.assertRaises(ValueError, decode, 2, "context", frame, Directory({}))

    def test_bad_frame(self):
        raw = encode(1, "absolute", [(0, 1, 0)], [])
        for value in (b"", raw[:-1], raw+b"x", raw[:-1]+b"\x01", b"\xff", b"\x03\x00\x02",
                      encode(1, "fixed", [(0, 1, 0)], [])):
            self.assertRaises(ValueError, decode, 1, "absolute", value)
        for rows in ([(0, 0, INF)], [(0, 0, 1), (47, 0, 1)], [(0, 384, 1)]):
            self.assertRaises(ValueError, encode, 3, "absolute", rows, [])
        for rows in ([(1, 0, 1)], [(12, 0, 1)], [(2, 0, 1)]*2):
            self.assertRaises(ValueError, encode, 3, "absolute", [], rows)

    def test_shared_cutoff(self):
        frames = {1: updates(i2=1, i3=1, i5=2), 2: updates(i4=2), 3: updates(i0=0),
                  4: updates(i1=9), 13: updates(i5=8), 14: updates(i7=8)}
        actual, notices, _, reply = separate(frames, [[] for _ in range(8)])
        idx = directories(history(actual))
        self.assertEqual(idx[0].entries, ((2,0,1), (3,0,1), (4,0,0), (14,0,8)))
        hidden = {i: reply(i)[0] for i in range(1, 8)}
        for mode in MODES:
            result = reports(mode, notices, hidden, idx, {})
            self.assertEqual(result[-1], hidden)
