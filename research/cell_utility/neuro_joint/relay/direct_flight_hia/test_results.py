import unittest
from statistics import median

from ..direct_flight.simulator import digest
from .report import read
from .warm import METHODS, REPEATS


class ResultTests(unittest.TestCase):
    def test_shared(self):
        run = read("results")
        self.assertEqual(run["source"], digest(read("source")))
        self.assertTrue(run["exact"])
        self.assertEqual(run["frames"]["frames"], 1152)
        self.assertEqual(run["masks"], run["service"]["calls"])
        self.assertEqual(run["frames"]["sequence_bytes"], run["frames"]["frame_bytes"]+8*1152)
        self.assertEqual(run["frames"]["frame_bytes"], 576*(72+8)+32*run["frames"]["records"])
        self.assertEqual(run["extras"]["calls"], 111)

    def test_warm(self):
        for j, name in enumerate(("time", "time_repeat")):
            run = read(name)
            self.assertEqual(run["reverse"], j)
            for method in METHODS:
                samples = run["warm"]["samples"][method]
                self.assertEqual(len(samples), REPEATS)
                for i in (0, 1):
                    self.assertEqual(median(x[i] for x in samples), run["warm"]["median"][method][i])
            self.assertEqual(run["online"]["python"]["gateway"], {})
            for language in ("hia", "c"):
                engine = run["online"][language]
                self.assertGreater(engine["total"][0], engine["gateway"]["invoke"][0])
                self.assertGreater(engine["gateway"]["pack"][0], 0)
