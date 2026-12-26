"""End-to-end local callbacks, authorization and recovery. No network."""
from contextlib import closing
from pathlib import Path
from secrets import token_hex
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from host import Controller, LEARN, SHADOW, Suggestion
from host.example import example
import stream_owner


USER = dict(kind="user", seq=0, cues=["flight", "status"])
ACT = dict(kind="assistant", seq=1, action="get_flight_status", parallel=False)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "local.db"
        self.now = 10
        self.host = Controller(self.path, "airline", create=True, clock=lambda: self.now)
        self.addCleanup(self.host.close)
        self.source, self.group = token_hex(32), token_hex(32)
        self.fit = self.host.grant(self.source, LEARN, until=50, approved=True)
        self.view = self.host.grant(self.source, SHADOW, until=100, approved=True)

    def episode(self, group=None):
        episode = self.host.start(self.source, group or self.group, 0, learn=self.fit)
        self.assertIsNone(episode.push(USER))
        self.assertIsNone(episode.push(ACT))
        return episode

    def version(self):
        return self.host.version(self.source, self.view)

    def test_minimal_example_and_shadow_only(self):
        self.assertEqual(example(), ("learned", "get_flight_status", 2))
        self.assertEqual(self.episode().finish(success=True), "learned")
        version = self.version()
        episode = self.host.start(self.source, token_hex(32), 0, shadow=self.view, expected=version)
        wanted = Suggestion("get_flight_status", 0, version)
        self.assertEqual(episode.push(USER), wanted)
        self.assertEqual(episode.push(USER), wanted)
        self.assertIsNone(episode.push(ACT))
        self.assertEqual(episode.finish(success=True), "observed")
        self.assertEqual(self.version(), version)
        self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(), (1,))

    def test_explicit_source_and_purpose(self):
        with self.assertRaises(ValueError):
            self.host.grant(token_hex(32), LEARN, until=40)
        with self.assertRaises(ValueError):
            self.host.grant(token_hex(32), LEARN, until=10, approved=True)
        for source, args in [(self.source, dict(learn=self.view)), (self.source, dict(shadow=self.fit)),
                             (token_hex(32), dict(learn=self.fit)), (token_hex(32), dict(shadow=self.view))]:
            with self.assertRaises(PermissionError):
                self.host.start(source, self.group, 0, **args)
        with self.assertRaises(ValueError):
            self.host.start(self.source, self.group, 0)
        with self.assertRaises(ValueError):
            stream_owner.Owner(self.path, "airline")

    def test_expiry_subtracts_contributions_and_clock_rollback_is_refused(self):
        self.episode().finish(success=True)
        pending = self.episode(token_hex(32))
        version = self.version()
        self.now = 50
        with self.assertRaises(PermissionError):
            pending.finish(success=True)
        self.assertNotEqual(self.version(), version)
        self.assertFalse(self.host._store._read()[2].any())
        self.now = 49
        with self.assertRaisesRegex(ValueError, "backwards"):
            self.version()
        self.now = 100
        with self.assertRaises(PermissionError):
            self.version()

    def test_expiry_inside_readout_releases_no_label(self):
        self.episode().finish(success=True)
        episode = self.host.start(self.source, token_hex(32), 0, shadow=self.view)
        original = stream_owner.heads
        def expire(total):
            self.now = 50
            return original(total)
        with patch.object(stream_owner, "heads", expire), self.assertRaises(PermissionError):
            episode.push(USER)
        self.now = 49
        with self.assertRaisesRegex(ValueError, "backwards"):
            self.version()
        self.assertFalse(self.host._store._read()[2].any())

    def test_withdrawal_during_session_across_connections(self):
        self.episode().finish(success=True)
        session = self.episode(token_hex(32))
        with closing(Controller(self.path, "airline", clock=lambda: self.now)) as second:
            self.assertEqual(second.withdraw(self.source), 2)
            self.assertEqual(second.withdraw(self.source), 0)
        with self.assertRaises(PermissionError):
            session.finish(success=True)
        self.assertFalse(self.host._store._read()[2].any())
        self.fit = self.host.grant(self.source, LEARN, until=60, approved=True)
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.episode()

    def test_revoke_only_shadow_and_reject_mixed_session(self):
        both = self.host.start(self.source, self.group, 0, learn=self.fit, shadow=self.view)
        both.push(USER)
        self.assertTrue(self.host.revoke(self.view))
        with self.assertRaises(PermissionError):
            both.push(ACT)
        self.assertEqual(self.episode().finish(success=True), "learned")

    def test_version_stale_at_start_during_prefix_and_at_commit(self):
        old = self.version()
        shadow = self.host.start(self.source, token_hex(32), 0, shadow=self.view)
        fit = self.episode(token_hex(32))
        self.episode().finish(success=True)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.host.start(self.source, token_hex(32), 0, shadow=self.view, expected=old)
        with self.assertRaisesRegex(ValueError, "stale"):
            shadow.push(USER)
        with self.assertRaisesRegex(ValueError, "stale"):
            fit.finish(success=True)

    def test_bad_suffix_aborts_entire_episode_and_persists_no_raw_values(self):
        secret = "private-content-never-store"
        bad = [dict(kind="end", seq=2, success=True), dict(kind="tool", seq=2, args=secret),
               dict(kind="tool", seq=3), dict(kind="user", seq=2, cues=[secret]),
               dict(ACT, seq=2), dict(USER, seq=False)]
        version = self.version()
        for item in bad:
            session = self.episode()
            with self.assertRaises(ValueError):
                session.push(item)
            with self.assertRaises(ValueError):
                session.finish(success=True)
        self.assertEqual(version, self.version())
        self.episode().finish(success=True)
        for file in self.path.parent.iterdir():
            raw = file.read_bytes()
            for token in (self.source, self.group, self.fit, self.view, secret, "get_flight_status"):
                self.assertNotIn(token.encode(), raw)

    def test_failed_and_retried_episodes_are_idempotent(self):
        initial = self.version()
        self.assertEqual(self.episode().finish(success=False), "failed")
        self.assertEqual(self.episode().finish(success=False), "duplicate")
        self.assertEqual(self.version(), initial)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.episode().finish(success=True)
        self.group = token_hex(32)
        self.episode().finish(success=True)
        version = self.version()
        retry = self.host.start(self.source, self.group, 0, learn=self.fit, shadow=self.view)
        self.assertIsNone(retry.push(USER))
        retry.push(ACT)
        self.assertEqual(retry.finish(success=True), "duplicate")
        self.assertEqual(self.version(), version)

    def test_abort_mid_transaction_and_after_commit_before_ack(self):
        # Credentials are passed over stdin, never command-line arguments or files.
        child = """
import json, os, sys
from host import Controller
from host.test_controller import USER, ACT
path, source, group, token, phase = json.load(sys.stdin)
owner = Controller(path, 'airline', clock=lambda: 10)
session = owner.start(source, group, 0, learn=token)
session.push(USER)
if phase == 1:
    os._exit(71)
session.push(ACT)
if phase == 2:
    original = owner._store._replace
    def crash(*args):
        original(*args)
        os._exit(72)
    owner._store._replace = crash
session.finish(success=True)
os._exit(73)
"""
        import json
        old = self.version()
        for phase in (1, 2, 3):
            request = json.dumps([str(self.path), self.source, self.group, self.fit, phase])
            process = subprocess.run([sys.executable, "-B", "-c", child], input=request, text=True,
                                     cwd=Path(__file__).resolve().parents[1], timeout=30)
            self.assertEqual(process.returncode, 70 + phase)
            self.assertEqual(self.version() == old, phase < 3)
            self.assertEqual(self.host._store.db.execute("SELECT count(*) FROM seen").fetchone(),
                             (int(phase == 3),))
        self.assertEqual(self.episode().finish(success=True), "duplicate")

    def test_inventory_failure_rejects_callbacks(self):
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM leases")
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.version()


if __name__ == "__main__":
    unittest.main()
