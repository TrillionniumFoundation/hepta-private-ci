"""Explicit opt-in only. Give this interpreter only the flags documented in README."""
import asyncio
import os
import unittest


@unittest.skipUnless(os.environ.get("TEST_AGENT_STREAM30") == "1", "isolated 0.30 SDK opt-in")
class IsolatedRunner(unittest.TestCase):
    def test_complete_matrix(self):
        from .trial import offline, study
        with offline():
            report = asyncio.run(study())
        self.assertEqual(report["aggregate"]["runners"], 10)
        self.assertEqual(report["aggregate"]["overlapping"], 10)
        self.assertEqual(report["partitions"]["duplicate"], 64)
        self.assertEqual(report["partitions"]["observed"], 64)
        self.assertEqual(report["partitions"]["shadow_hints"], 128)
        self.assertEqual(report["cases"]["shadow"]["right"], 3)
        self.assertEqual(report["cases"]["contrary"]["status"], "observed")
        self.assertEqual(report["active"], 0)
