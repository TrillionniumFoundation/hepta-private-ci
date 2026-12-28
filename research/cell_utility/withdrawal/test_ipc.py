from contextlib import closing
from pathlib import Path
import tempfile
import unittest

from .authority import Answer, Plan, Refused, Service
from .ipc import CTX, Peer
from .study import ATTEMPTS, run


class MultiprocessTests(unittest.TestCase):
    def setUp(self):
        row = (Answer("joint", 2, 3), Answer("claude", 1, 4), Answer("gpt", 1, 5), None)
        self.plan = Plan("toy", "probe", ("e0", "e1"), (row, row))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)

    def test_withdrawal_races_strict_commit(self):
        db = self.directory / "race.db"
        with closing(Service(db, self.plan, initialize=True)) as initial:
            old = initial.view()
            barrier = CTX.Barrier(2)
            claimant = Peer("service", db, self.plan, expected=old.issuer, barrier=barrier)
            self.addCleanup(claimant.close)
            admin = Peer("service", db, self.plan, expected=old.issuer, barrier=barrier)
            self.addCleanup(admin.close)
            claimant.send("commit", 3, 1, old, parallel=True)
            admin.send("update", old, "claude", parallel=True)
            current = admin.receive()
            # The reply can arrive after the update even when admission preceded it.
            try:
                answer = claimant.receive()
            except Refused as exc:
                self.assertEqual(str(exc), "stale or empty")
                self.assertEqual(claimant.call("commit", 3, 1, current), self.plan.table[0][2])
                expected = (1, current.commitment)
            else:
                self.assertEqual(answer, self.plan.table[0][0])
                with self.assertRaisesRegex(Refused, "replay"):
                    claimant.call("commit", 3, 1, current)
                expected = (0, old.commitment)
            with self.assertRaisesRegex(Refused, "stale or empty"):
                claimant.call("commit", 3, 2, old)
            log = initial.db.execute("SELECT revision, answer FROM admissions").fetchall()
            self.assertEqual(log, [expected])

    def test_disconnection_withdrawal_recovery_and_races(self):
        result = run(self.plan, self.directory)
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
