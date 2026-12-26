from tempfile import TemporaryDirectory
import unittest

from ...durable import Refused
from ..sole import authority
from .custody import owner, blocked, independent, publisher_exit
from .timed import Attempt


class Control(unittest.TestCase):
    def test_owner_exit(self):
        with TemporaryDirectory() as root:
            self.assertTrue(publisher_exit(root)["denied"])

    def test_delay(self):
        with TemporaryDirectory() as root:
            with owner(root):
                authority.initialize(root, "sole")
            held = Attempt(root, "once_parallel", "reader", "reply", 10_000_000_000)
            try:
                self.assertTrue(held.open)
                self.assertEqual(held.step(1, b"B", 5_000_000_000), b"K")
                self.assertIsNone(held.step(2, b"M\x01"))
                self.assertFalse(held.open)
                self.assertEqual(held.timeout["alive"], 1)
                self.assertTrue(held.group.pause.noticed.is_set())
                self.assertTrue(blocked(root))
                self.assertTrue(independent(root))
                self.assertEqual(held.group.alive(), 1)
                with self.assertRaises(Refused):
                    held.step(3, b"R\x01")
            finally:
                held.close()
            self.assertFalse(blocked(root))
            resumed = Attempt(root, "once_parallel", budget=10_000_000_000)
            try:
                self.assertTrue(resumed.open)
                self.assertEqual(resumed.channel.prefix, (1, 0, 1))
                self.assertEqual(resumed.step(2, budget=5_000_000_000), b"\x01")
                self.assertEqual(resumed.channel.detail[-1], 1)
            finally:
                resumed.close()
