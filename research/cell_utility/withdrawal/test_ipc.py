from pathlib import Path
import tempfile
import unittest

from .authority import Answer, Plan
from .study import ATTEMPTS, run


class MultiprocessTests(unittest.TestCase):
    def test_disconnection_withdrawal_recovery_and_races(self):
        row = (Answer("joint", 2, 3), Answer("claude", 1, 4), Answer("gpt", 1, 5), None)
        plan = Plan("toy", "probe", ("e0", "e1"), (row, row))
        with tempfile.TemporaryDirectory() as tmp:
            result = run(plan, Path(tmp))
        self.assertTrue(result["inherited"])
        self.assertTrue(result["lost_ack_replay_denied"])
        self.assertTrue(result["restarted_host_stale_session_denied"])
        self.assertEqual(result["concurrent_single_winners"], 2)
        self.assertEqual(result["strict_admissions"], 4)
        self.assertEqual(result["after"], "gpt")
        stats = result["partition"]
        self.assertEqual(stats["strict_unavailable"], ATTEMPTS)
        self.assertEqual(stats["strict_stale"], 0)
        for lease in stats["leases"]:
            self.assertEqual(lease["stale"] + lease["unavailable"], ATTEMPTS)
            self.assertGreater(lease["unavailable"], 0)
            last = lease["last_stale_check_ms_from_update_ack"]
            if last is not None:
                self.assertLess(last, lease["ttl_ms"])
                self.assertLess(last, lease["first_denial_ms_from_update_ack"])
