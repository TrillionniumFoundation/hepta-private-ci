from tempfile import TemporaryDirectory
import unittest

from .durable import initialize, Refused
from .engine import Pair, FAULTS, WIDTH


def scripted():
    return [b"B"]+[x for _ in range(WIDTH+1) for x in (b"M\x01", b"R\x01")]+[b"E", b"F"]


class Recovery(unittest.TestCase):
    def test_restart(self):
        for phase in FAULTS:
            with self.subTest(phase), TemporaryDirectory() as folder:
                initialize(folder)
                seen = False
                pair = Pair(folder, phase)
                commands = scripted()
                for i, op in enumerate(commands, 1):
                    answer = pair.step(i, op)
                    if answer is None:
                        self.assertFalse(seen)
                        self.assertEqual(pair.close(), (81, 82))
                        seen = True
                        pair = Pair(folder)
                        self.assertEqual(pair.known, i-1)
                        self.assertEqual(pair.confirmed, WIDTH+1 if phase == "finish" else WIDTH)
                        answer = pair.step(i, op)
                        self.assertEqual(pair.metrics[3], int(phase != "before"))
                    self.assertIsNotNone(answer)
                self.assertTrue(seen)
                last = pair.metrics
                self.assertEqual(last[0], WIDTH+1)
                self.assertEqual(pair.step(i, op), answer)
                self.assertEqual(pair.metrics, last)
                pair.close()
                with self.assertRaises(Refused):
                    Pair(folder, version="other")
                pair = Pair(folder)
                self.assertEqual(pair.step(i, op), answer)
                self.assertEqual(pair.metrics[1:4], (0, 0, 0))
                pair.close()
