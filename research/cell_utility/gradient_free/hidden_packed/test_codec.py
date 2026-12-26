"""Tests on generated rows, including malformed packets and rank deficiency."""
import unittest

import numpy as np

import hybrid as h
from . import calibrate as cal, codec as q


class TestPacking(unittest.TestCase):
    def test_exact_codes(self):
        for bits in (8, 12, 16):
            for n in (8, 9, 65535):
                x = np.arange(n, dtype=np.uint16) % (2**bits-1)
                raw = q.pack(x, bits)
                self.assertEqual(len(raw), (n*bits+7)//8)
                np.testing.assert_array_equal(q.unpack(raw, n, bits), x)
                with self.assertRaises(ValueError):
                    q.unpack(raw[:-1], n, bits)
            with self.assertRaises(ValueError):
                q.pack(np.array([2**bits-1], np.uint16), bits)
        with self.assertRaises(ValueError):
            q.unpack(bytes([0, 16]), 1, 12)
        with self.assertRaises(ValueError):
            q.unpack(bytes([255, 15]), 1, 12)

    def test_unequal_row_counts_and_deletion(self):
        rng = np.random.default_rng(1)
        cfg = q.Config(48, 12, 2., .1)
        c = q.center_packet(q.k.unit(rng.normal(size=(48, 96))))
        mapping = q.Map.restore(cfg, c)
        raw = cfg.serialize(c)
        self.assertEqual(q.Config.read(raw), (cfg, c, b""))
        state = q.Sum(cfg)
        for t, rows in [(0, 160), (12, 30), (11, 15)]:
            x = h.augment(rng.normal(size=(rows, 96)))
            z = mapping.transform(x)
            packet = q.encode(z, 2, cfg)
            self.assertEqual(len(packet), cfg.task_bytes)
            label, g = q.decode(packet, rows, cfg)
            self.assertEqual(label, 2)
            derived = np.ldexp(g.astype(float), -32)
            self.assertGreater(np.linalg.eigvalsh(derived).min(), -1e-7)
            self.assertLess(np.linalg.norm(derived-z.T @ z*(336.9/rows)), .25)
            state.update(t, (packet, rows))
            if t == 0:
                initial = state.checksum()
        with self.assertRaises(ValueError):
            state.update(12, (packet, 15))
        with self.assertRaises(ValueError):
            state.update(0)
        state.update(12)
        state.update(11)
        self.assertEqual(initial, state.checksum())
        with self.assertRaises(ValueError):
            state.update(12)

    def test_rank_deficient(self):
        for bits in (8, 12, 16):
            cfg = q.Config(0, bits, 2., 10.)
            z = h.augment(np.zeros((50, 96)))
            packet = q.encode(z, 0, cfg)
            _, raw = q.decode(packet, 50, cfg)
            self.assertAlmostEqual(float(raw[-1, -1])/(2**32), 336.9, 3)
            self.assertEqual(np.count_nonzero(raw), 1)
            bad = packet[:1]+np.array([1e25], "<f4").tobytes()+packet[5:]
            with self.assertRaises(ValueError):
                q.decode(bad, 50, cfg)
            with self.assertRaises(ValueError):
                q.decode(packet[:-1], 50, cfg)

    def test_grid_and_budget(self):
        rows = [dict(m=m, bits=b, macro=.7, bytes=q.Config(m, b, 2., .1).budget())
                for m, b in q.CANDIDATES]
        self.assertEqual(cal.choose(rows), 0)
        self.assertEqual(len(rows), 7)
        self.assertLess(max(r["bytes"] for r in rows), q.LIMIT)
        self.assertGreater(q.Config(192, 16, 2., .1).budget(), q.LIMIT)
        with self.assertRaises(ValueError):
            cal.choose(rows[:-1])
