from tempfile import TemporaryDirectory
import unittest

from ...replay import steps
from . import state, transport as t


class Transport(unittest.TestCase):
    def test_restore_mid_flight(self):
        sample = ((((1, 1), (1, 2), (13, 4)), ((1, 3), (0, 2)), ((1, 5),)),)
        reference = None
        for mode in state.NAMES:
            with TemporaryDirectory() as root:
                t.create(root, mode)
                channel = t.pair(root, mode)
                trace = []
                for index, op in enumerate(steps((sample*5,)), 1):
                    got = channel.step(index, op)
                    self.assertIsNotNone(got)
                    before = t.canonical(root, mode)
                    trace.append((got, before))
                    if index in (2, 5, 32, 35):
                        channel.close()
                        channel = t.pair(root, mode)
                        self.assertEqual(channel.known, index)
                        self.assertEqual(channel.step(index, op), got)
                        self.assertEqual(channel.metrics[1:4], (0, 0, 0))
                        self.assertEqual(before, t.canonical(root, mode))
                channel.close()
                if reference is None:
                    reference = trace
                self.assertEqual(trace, reference)
