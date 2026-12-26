from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from ..direct_flight_closed.test_formula import updates
from ..direct_flight_closed.formula import direct
from .build import build
from .adapter import Native, verify, allocate, prepare, python


class Batch(unittest.TestCase):
    def test_correct(self):
        with TemporaryDirectory() as d:
            _, calls, _, _ = build(Path(d))
        report = verify(calls)
        self.assertEqual(report["bad_masks"], 21)
        self.assertEqual(report["bad_shapes"], 6)
        for items in ([], [(0, updates(3, i2=12))],
                      [(0, updates(4, i2=12, i7=12)), (0, updates(3, i0=11))]):
            old = direct([], items)
            planned = prepare([], items)
            self.assertEqual(planned.stats, old.stats)
            self.assertEqual(planned.terms, old.terms)
            self.assertEqual(allocate(planned, python), old.shares)
            for k in ("c", "hia", "c_batch", "hia_batch"):
                method = Native(calls, k)
                self.assertEqual(allocate(planned, method), old.shares)
                framed = method.frame(planned.terms)
                self.assertEqual(method.read(method.encoded(framed)), python(planned.terms))
