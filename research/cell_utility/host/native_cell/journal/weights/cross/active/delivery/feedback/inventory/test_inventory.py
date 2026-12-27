"""Synthetic checks only. No archive is opened by these tests."""
import asyncio
from bisect import bisect_right
from itertools import product
import os
from tempfile import gettempdir
import unittest

from .codec import ARMS, State, Table, bare, check_report, decode, encode, report, symbols, word
from .prices import compare


class Codec(unittest.TestCase):
    def test_shortest(self):
        for d in range(1, 27):
            for low in range(d):
                for width in (1, d-low):
                    wire = word(low, width, d)
                    v, scale = int.from_bytes(wire, "big"), 256**len(wire)
                    self.assertTrue((v-1)*d < low*scale <= v*d < (low+width)*scale)
                    if wire:
                        unit = scale//256
                        self.assertGreaterEqual(((low*unit+d-1)//d)*d, (low+width)*unit)
        self.assertEqual(word(65536, 1, 65537), bytes([255, 255, 1]))

    def test_inventory(self):
        t = Table(2)
        n = 0
        for prefix in product(range(5), repeat=4):
            xs = (*prefix, 0)
            try:
                bare(xs, 2)
            except ValueError:
                continue
            n += 1
            for arm in ("U", "T", "E"):
                data, nxt = encode(arm, t, xs)
                decoded, end = decode(arm, t, data, 5)
                self.assertEqual(xs, decoded)
                self.assertEqual(end.rows, nxt.rows)
                with self.assertRaises(ValueError):
                    decode(arm, t, data+b"\x00", 5)
            self.assertFalse(any(t.global_counts))
        self.assertGreater(n, 180)

    def test_proof(self):
        xs = symbols((((2, 3, 3), (3, 3)), (), ((3,),)), 3)
        self.assertEqual(xs, (2, 6, 6, 3, 6, 0, 0, 3, 0))
        proof = report(xs, 3, 12, False)
        check_report(proof, xs, 3, 12, False)
        for i in range(len(proof)):
            with self.assertRaises(ValueError):
                check_report(proof[:i]+bytes([proof[i] ^ 1])+proof[i+1:], xs, 3, 12, False)
        for invalid in ((4, 0), (1, 0, 4, 0), (1,)+(4,)*16+(0,), (1,)*65+(0,)):
            with self.assertRaises(ValueError):
                bare(invalid, 3)

    def test_repeated(self):
        samples = ((1, 15, 0, 2, 0), (3, 3, 0), (0,), (2, 18, 17, 0))
        for arm in ARMS:
            a, b = [State("airline", arm) for _ in range(2)]
            for phase in range(3):
                for xs in samples:
                    wire, t = a.request(xs)
                    actual, u = b.read(wire)
                    self.assertEqual(xs, actual)
                    self.assertEqual(t.global_counts, u.global_counts)
                    self.assertEqual(a.table.rows, b.table.rows)
                    self.assertIsNot(a.table, b.table)
                    with self.assertRaises(ValueError):
                        b.read(wire[:1]+bytes([wire[1]^1])+wire[2:])
                    a.commit(t)
                    b.commit(u)
                    with self.assertRaises(ValueError):
                        b.read(wire)
                if phase == 1 and arm == "X":
                    a.retire()
                    b.retire()
                if phase < 2:
                    a.advance()
                    b.advance()
            self.assertEqual(a.updates, dict(H=12, S=4, X=3).get(arm, 0))
            if arm == "X":
                self.assertFalse(any(b.table.global_counts))

    def test_budget(self):
        for a, b in [([3, 8, 12], [2, 9, 12]), ([2, 3], [5, 7]), ([1], [1])]:
            x = compare(a, b)
            gaps = [bisect_right(a, k)-bisect_right(b, k) for k in range(max(a+b)+1)]
            self.assertEqual([min(gaps), max(gaps)], [x["worst"], x["best"]])
            self.assertEqual([sum(v > 0 for v in gaps), gaps.count(0), sum(v < 0 for v in gaps)],
                             [x["win"], x["tie"], x["loss"]])


@unittest.skipUnless("HEPTA_CELL_BIN" in os.environ, "local SDK + native worker")
class Sdk(unittest.TestCase):
    def test_all(self):
        from host.native_cell.exercise import offline
        from .run import experiment
        from .service import projection
        from collections import Counter
        gettempdir()
        worker = os.environ["HEPTA_CELL_BIN"]
        bad = [{"role": "user"}, {"role": "assistant", "tool_calls": [{"requestor": "assistant"}]}]
        dropped = Counter()
        self.assertEqual(tuple(projection("airline", bad, dropped)), ())
        self.assertEqual(dropped["dropped_windows"], 1)
        windows = (((1, 2), (4,)), (), ((2, 2, 1),))
        data = dict(early=[windows], late=[((),), windows], repeat=[windows])
        with offline():
            result = asyncio.run(experiment("airline", worker, data))
        self.assertEqual(result["stats"]["late"]["parallel"], 2)
        for arm in ARMS:
            log = result["services"][arm]
            self.assertEqual(log["learned"], dict(H=4, X=1, S=1).get(arm, 0))
            self.assertEqual(log["legs"]["probe_invalid_receiver"][0], 2)
            self.assertEqual(log["legs"]["probe_duplicate_receiver"][0], 3)
            self.assertEqual(log["legs"]["probe_report_review"][0], 1)
            self.assertEqual(result["prices"]["combined"]["capacity"][arm], 4)
