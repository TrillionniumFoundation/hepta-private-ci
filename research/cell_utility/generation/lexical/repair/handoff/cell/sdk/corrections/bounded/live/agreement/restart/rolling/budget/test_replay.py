from tempfile import TemporaryDirectory
import unittest

from .trace import read, launch, submit
from .replay import prepare, reference, SETUP_NS


class Progress(unittest.TestCase):
    def test_original_state(self):
        first, last = reference()
        self.assertEqual((first[0], last[0]), (15, 16))

    def test_read_current_consumption(self):
        with TemporaryDirectory() as root:
            active = prepare(root, "reader_exit")
            try:
                self.assertIsNone(submit(active, b"E", SETUP_NS))
                self.assertTrue(active.monitor[6])
            finally:
                active.close()
            previous, confirmed = read(root)
            self.assertEqual(previous, "consumed")
            second = launch(root, SETUP_NS)
            try:
                self.assertEqual(second.channel.prefix, (1, 0, 1))
                self.assertEqual(submit(second, None, SETUP_NS), b"K")
                self.assertEqual(second.channel.detail[-1], 1)
            finally:
                second.close()
            final, same = read(root)
            self.assertEqual(final, "done")
            self.assertEqual(confirmed, same)
