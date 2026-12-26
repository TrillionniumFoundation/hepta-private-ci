import unittest

from ..replay import toy
from .instrumentation import calibration
from .replay import execute


class Measures(unittest.TestCase):
    def test_writes(self):
        report = calibration()
        self.assertEqual(report["read_only"]["wchar"], 0)
        self.assertGreaterEqual(report["transaction"]["wchar"], 32768)

    def test_pipe(self):
        observed, reference = execute(toy(), 4)
        control, no_checkpoint = execute(toy(), 0)
        self.assertEqual(reference, no_checkpoint)
        self.assertEqual(observed["work"]["reader"]["db_wchar"], control["work"]["reader"]["db_wchar"])
        self.assertEqual(observed["work"]["sender"]["transactions"], control["work"]["sender"]["transactions"])
        self.assertGreater(observed["work"]["sender"]["logical"], control["work"]["sender"]["logical"])
