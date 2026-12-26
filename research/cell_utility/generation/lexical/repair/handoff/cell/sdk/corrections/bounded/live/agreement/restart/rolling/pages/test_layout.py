from tempfile import TemporaryDirectory
import unittest

from ..delta import transport
from .layout import PAGES, MODES, page, survey, calibration


class Layout(unittest.TestCase):
    def test_pragma(self):
        for p in PAGES:
            for mode in MODES:
                with TemporaryDirectory() as root, page(p):
                    transport.create(root, mode)
                    for stats in survey(p, root).values():
                        self.assertEqual(stats["page_size"], p)
                        self.assertEqual(stats["synchronous"], 2)
                        self.assertEqual(stats["journal_mode"], "delete")

    def test_record(self):
        for p in PAGES:
            small = calibration(p, 16)
            large = calibration(p, 8192)
            self.assertEqual(small["overflow"], 0)
            self.assertGreater(large["overflow"], 0)
            self.assertGreater(large["wchar"], small["wchar"])
            self.assertGreater(large["syscw"], small["syscw"])
