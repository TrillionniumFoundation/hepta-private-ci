"""Small artificial meter examples only. Never construct a hardware report."""
import unittest
from math import inf

if __package__:
    from .bounds import bounds, flip, paired
    from .summarize import diagnostics, meter_choice
else:
    from bounds import bounds, flip, paired
    from summarize import diagnostics, meter_choice


def window(joules, integral, seconds=5., hit=1):
    return dict(counter_J=joules, integrated_J=integral, resets=0, counter_changes=15,
                power_changes=30, samples=100, max_gap_ms=70., seconds=seconds,
                compute_min=1, compute_max=1, graphics_max=0, temp_C_max=55,
                util_max=0, boundary_ms=.5, fits=[[hit]] * 3)


class BoundsTest(unittest.TestCase):
    def setUp(self):
        self.m = window(165., 160., 6.)
        self.f = window(100., 110.)
        self.rows = {("load", 0, "-"): window(260., 250.)}
        for b in range(3):
            for mode, tag, d in (("idle", "-", window(50., 50.)),
                                 ("fixed", "F", self.f), ("fixed", "B", self.m)):
                self.rows[mode, b, tag] = d.copy()

    def test_gross(self):
        self.assertEqual(bounds(self.m, self.f, "counter_J"), (160/110, 165/100))
        self.assertAlmostEqual(flip((1.5, 2.1)), .2)
        self.assertAlmostEqual(flip((.1, .8)), .2/1.8)
        self.assertEqual(flip((.9, 1.3)), 0.)

    def test_common_baseline(self):
        self.assertEqual(bounds(self.m, self.f, "counter_J", 10), (160/110, 105/50))
        self.assertIsNone(bounds(self.m, self.f, "counter_J", 20))

    def test_censored_paid_window(self):
        self.m["fits"] = [[0], [1], [1]]
        self.assertEqual(bounds(self.m, self.f, "counter_J", retries=True), (160/110, inf))
        self.assertEqual(bounds(self.f, self.m, "counter_J", retries=True), (0., 110/160))
        self.assertEqual(bounds(self.m, self.m, "counter_J", retries=True), (0., inf))

    def test_pair_before_median(self):
        for b, (m, f) in enumerate(((20, 10), (20, 20), (300, 100))):
            self.rows["fixed", b, "B"] = window(m, m)
            self.rows["fixed", b, "F"] = window(f, f)
        self.assertEqual(paired(self.rows, "fixed", "B", "counter_J"), ((2., 2.), (1., 3.)))

    def test_missing_and_shared(self):
        a = self.rows["fixed", 0, "F"]
        self.assertEqual(meter_choice(self.rows), "counter_J")
        self.assertEqual(diagnostics(self.rows, "counter_J"), ([], []))
        a["compute_max"] = 2
        self.assertIn("fixed0F/other_process", diagnostics(self.rows, "counter_J")[0])
        a["counter_J"] = None
        self.assertEqual(meter_choice(self.rows), "integrated_J")
        a["integrated_J"] = None
        self.assertIsNone(meter_choice(self.rows))
        self.assertIn("no_common_meter", diagnostics(self.rows, None)[0])

    def test_noisy_meter(self):
        a = self.rows["fixed", 0, "F"]
        a["integrated_J"] = 130
        self.assertIn("fixed0F/counter_power_gap", diagnostics(self.rows, "counter_J")[0])
        a["resets"] = 1
        self.assertIn("fixed0F/meter_reset", diagnostics(self.rows, "integrated_J")[0])


if __name__ == "__main__":
    unittest.main()
