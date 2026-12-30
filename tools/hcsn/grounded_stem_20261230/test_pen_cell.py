import struct
import unittest
import numpy as np
from pen_cell import (packet_array, run, dtw, lowpass, THETA, SLOT,
                      rows_and_controls, decide)
from pen_shapes import bank
from pen_eval import verify_lock, metrics


def packet(a):
    return b"PEN8RAW1" + struct.pack("<I", len(a)) + a.astype("u1").tobytes()


class Pen(unittest.TestCase):
    def setUp(self):
        p, ix = bank()
        self.a = np.rint(50+50*p[ix]).astype("u1")

    def test_lock(self):
        self.assertEqual(len(verify_lock()), 64)

    def test_range_length(self):
        wire = packet(self.a)
        self.assertTrue(np.array_equal(self.a, packet_array(wire)))
        for v in (wire[1:], wire[:-1], wire + b"0", wire[:-1]+b"e",
                  wire[:8]+b"\0"*4, bytearray(wire)):
            with self.assertRaises(ValueError):
                packet_array(v)

    def test_hand_paths(self):
        out, vm = run(packet(self.a))
        self.assertEqual(vm["vm_calls"], 10)
        for p in out.values():
            self.assertEqual(p.tolist(), list(range(10)))

    def test_theta_step(self):
        a = self.a.astype(float)*.02-1
        for i in range(2):
            s, values = THETA.initial(), []
            for p in a[3, :, i]:
                s = THETA.lowpass_step(s, SLOT, value=float(p))
                values.append(THETA.output(s))
            np.testing.assert_allclose(values, lowpass(a)[3, :, i], atol=1e-14, rtol=0)

    def test_dtw(self):
        a = self.a.astype(float)*.02-1
        d = dtw(a, a)
        np.testing.assert_allclose(d, d.T, atol=1e-14, rtol=0)
        np.testing.assert_allclose(d.diagonal(), 0, atol=1e-14, rtol=0)

    def test_isolation(self):
        raw = self.a
        x = rows_and_controls(raw)[1]
        y = rows_and_controls(raw[3:4])[1]
        z = rows_and_controls(raw[::-1])[1]
        for k in x:
            np.testing.assert_array_equal(y[k][0], x[k][3])
            np.testing.assert_array_equal(z[k], x[k][::-1])

    def test_tie_counted(self):
        self.assertEqual(decide(np.array([[2, 2, 1]])).tolist(), [-1])
        y = np.arange(10)
        r = metrics(y, np.r_[-1, y[1:]], y)
        self.assertEqual((r["abstained"], r["correct"], r["n"]), (1, 9, 10))
