import unittest

from .replay import normal, clean_reference, exercise


class Handoff(unittest.TestCase):
    def test_reply(self):
        reference = clean_reference(False)
        for role in ("sender", "host"):
            row = exercise("once_parallel", role, "reply", reference)
            self.assertTrue(row["exclusion"]["held"])
            self.assertEqual(row["readback"]["finished"], role == "sender")

    def test_start(self):
        row = exercise("twice_serial", "host", "start", clean_reference(False))
        self.assertFalse(row["readback"]["admitted"])
        self.assertTrue(row["exclusion"]["denied_independent"])

    def test_resume(self):
        report = normal("second_staged", ("once_serial",), clean_reference(True))
        self.assertEqual(report["once_serial"]["recovered"]["repeated"], 1)
