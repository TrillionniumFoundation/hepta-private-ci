import unittest
import numpy as np
from utter_cell import gate, FS, P, coefficients, render
from utter_eval import physics, shuffled, frozen
from utter_probe import fundamental


class Utter(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(len(frozen()["utter"]), 64)

    def test_filter(self):
        o = physics()
        self.assertLess(o["max_pole_radius"], 1.)
        self.assertLess(o["max_pole_frequency_error_hz"], 1.e-9)
        self.assertLess(o["max_abs_impulse_spectrum_error"], 1.e-9)

    def test_reject(self):
        for args in ((10, 90, 1), (0, 120, 0), (3, 1000, 1), (True, 120, 1)):
            with self.assertRaises(ValueError):
                render(*args)
        for args in ((1000, 0), (FS/2, 300)):
            with self.assertRaises(ValueError):
                coefficients(*args)

    def test_gate(self):
        s = gate(40)
        np.testing.assert_allclose(s, 1-s[::-1], atol=1e-14)
        self.assertTrue(np.all(np.diff(s) > 0) and s[0] == 0 and s[-1] == 1)

    def test_estimator(self):
        x = np.sin(2*np.pi*135*np.arange(2047)/FS)
        self.assertLess(abs(fundamental(x)-135), .1)
        for v in (x, x[:-1]):
            np.testing.assert_allclose(abs(np.fft.rfft(v)), abs(np.fft.rfft(shuffled(v))),
                                       atol=1.e-11)

    def test_lexicon(self):
        self.assertEqual(len(P["words"]), 10)
        for entry in P["words"]:
            for phone, ms, db in entry:
                self.assertIn(phone, P["mix"])
                self.assertTrue(ms > 0 and db <= 0)
