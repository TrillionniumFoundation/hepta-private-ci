from tempfile import TemporaryDirectory
import unittest

from ..durable import Refused
from .engine import CheckpointPair, CUTS
from .snapshot import create, verify, probe, stop


def stream():
    return [op for _ in range(9) for op in (b"B", b"M\x01", b"R\x01", b"E")]+[b"F"]


class Checkpoint(unittest.TestCase):
    def test_roll(self):
        for k in (1, 4, 0):
            with TemporaryDirectory() as root:
                create(root, k)
                pair = CheckpointPair(root, k)
                for i, op in enumerate(stream(), 1):
                    self.assertTrue(pair.step(i, op))
                    if op == b"E":
                        tail, _, _, count = probe(root, k, i)
                        self.assertEqual(tail, count % k if k else count)
                logs = pair.close()
                self.assertEqual(logs["sender"]["snapshots"], 9//k if k else 0)
                self.assertGreater(logs["reader"]["logical"], 0)
                stop(root, partial=True)
                with self.assertRaises(Refused):
                    verify(root, k)

    def test_faults(self):
        for cut in CUTS:
            with TemporaryDirectory() as root:
                create(root, 4)
                pair = CheckpointPair(root, 4, cut)
                seen = False
                for i, op in enumerate(stream(), 1):
                    reply = pair.step(i, op)
                    if reply is None:
                        pair.close()
                        self.assertFalse(seen)
                        pair = CheckpointPair(root, 4)
                        self.assertEqual(pair.known, i-1+int(cut == "after_commit"))
                        reply = pair.step(i, op)
                        seen = True
                    self.assertTrue(reply)
                self.assertTrue(seen)
                self.assertEqual(pair.metrics[0], 9)
                pair.close()
