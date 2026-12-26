from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

import numpy as np

from stream_owner import CHECK, FIT, Owner, simulation_events

GROUP = "1" * 64


def episode(success=True):
    return [
        dict(seq=0, kind="user", cues=["flight"]),
        dict(seq=1, kind="assistant", action="get_flight_status", parallel=False),
        dict(seq=2, kind="tool"),
        dict(seq=3, kind="assistant", action="reply", parallel=False),
        dict(seq=4, kind="end", success=success),
    ]


class StreamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "owner.db"
        self.owner = Owner(self.path, "airline")
        self.addCleanup(self.owner.close)
        self.check = self.owner.grant(CHECK, approved=True)
        self.fit = self.owner.grant(FIT, approved=True)
        self.empty = self.owner.version(self.check)

    def test_grants_must_be_explicit_and_separate(self):
        for scope, flag in [(FIT, False), (CHECK, 1), ("export", True)]:
            with self.assertRaises(ValueError):
                self.owner.grant(scope, approved=flag)
        with self.assertRaises(PermissionError):
            self.owner.version(self.fit)
        with self.assertRaises(PermissionError):
            self.owner.ingest(self.check, GROUP, 0, episode())
        with self.assertRaises(ValueError):
            self.owner.preview(self.check, self.empty)

    def test_inactive_authority_does_not_start_iterator(self):
        def quarantine():
            self.fail("unexpected observation")
            yield None

        self.owner.revoke(self.fit)
        with self.assertRaises(PermissionError):
            self.owner.ingest(self.fit, GROUP, 0, quarantine())

    def test_preserve_outcome_on_replay(self):
        self.assertEqual(self.owner.ingest(self.fit, GROUP, 0, episode(False)), "failed")
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.owner.ingest(self.fit, GROUP, 0, episode())
        self.assertEqual(self.owner.version(self.check), self.empty)

    def test_strict_structure_and_atomic_suffix(self):
        for index, invalid in [
            (0, {"text": "rejected"}), (0, {"cues": ["arbitrary"]}),
            (1, {"action": "unlisted"}), (1, {"parallel": 0}),
            (2, {"seq": 1}), (2, {"arguments": {}}), (3, {"seq": True}),
            (4, {"success": 1}), (4, {"reason": "rejected"}),
        ]:
            rows = episode()
            rows[index].update(invalid)
            with self.assertRaises(ValueError):
                self.owner.ingest(self.fit, GROUP, 0, rows)
        for rows in ([], episode()[:-1], episode()+[dict(seq=5, kind="tool")]):
            with self.assertRaises(ValueError):
                self.owner.ingest(self.fit, GROUP, 0, rows)
        self.assertEqual(self.owner.version(self.check), self.empty)
        self.assertEqual(self.owner.ingest(self.fit, GROUP, 0, episode()), "learned")

    def test_concurrent_withdrawal_before_commit(self):
        def in_flight():
            yield from episode()[:-1]
            with closing(Owner(self.path, "airline")) as other:
                other.revoke(self.fit)
            yield episode()[-1]

        with self.assertRaises(PermissionError):
            self.owner.ingest(self.fit, GROUP, 0, in_flight())
        self.assertFalse(self.owner._read()[2].any())

    def test_duplicate_and_other_grant_after_restart(self):
        self.owner.ingest(self.fit, GROUP, 0, episode())
        version = self.owner.version(self.check)
        with closing(Owner(self.path, "airline")) as other:
            self.assertEqual(other.ingest(self.fit, GROUP, 0, episode()), "duplicate")
            self.assertEqual(other.version(self.check), version)
            new = other.grant(FIT, approved=True)
            with self.assertRaisesRegex(ValueError, "conflicting"):
                other.ingest(new, GROUP, 0, episode())
            self.assertTrue(other.revoke(self.fit))
            self.assertFalse(other.revoke(self.fit))
            with self.assertRaisesRegex(ValueError, "withdrawn"):
                other.ingest(new, GROUP, 0, episode())
        with self.assertRaisesRegex(ValueError, "stale"):
            self.owner.preview(self.check, version)

    def test_subtraction_restores_parameters_without_reusing_version(self):
        self.owner.ingest(self.fit, GROUP, 0, episode())
        first = self.owner.version(self.check)
        weights = self.owner.preview(self.check, first)
        other = self.owner.grant(FIT, approved=True)
        self.owner.ingest(other, GROUP, 1, episode())
        self.owner.revoke(other)
        after = self.owner.version(self.check)
        self.assertNotEqual(after, first)
        self.assertEqual(self.owner.preview(self.check, after), weights)
        with self.assertRaises(ValueError):
            self.owner.preview(self.check, first)
        self.owner.revoke(self.check)
        with self.assertRaises(PermissionError):
            self.owner.preview(self.check, after)
        np.testing.assert_array_equal(self.owner._read()[2][:, 64, 64], [1, 1])

    def test_failed_sql_update_rolls_back_inventory(self):
        self.owner.db.execute("""CREATE TEMP TRIGGER fail BEFORE UPDATE ON grants
                             BEGIN SELECT RAISE(ABORT,'simulated interruption'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.owner.ingest(self.fit, GROUP, 0, episode())
        self.assertEqual(self.owner.version(self.check), self.empty)
        self.owner.db.execute("DROP TRIGGER fail")
        self.assertEqual(self.owner.ingest(self.fit, GROUP, 0, episode()), "learned")

    def test_missing_contribution_and_domain_mismatch_refused(self):
        self.owner.ingest(self.fit, GROUP, 0, episode())
        with self.assertRaisesRegex(ValueError, "state identity"):
            Owner(self.path, "retail")
        self.owner.db.execute("DELETE FROM grants WHERE purpose=?", (FIT,))
        with self.assertRaisesRegex(ValueError, "inventory"):
            Owner(self.path, "airline")

    def test_fixture_projects_only_visible_fields(self):
        example = dict(reward_info=dict(reward=1), messages=[
            dict(role="user", content="private flight"),
            dict(role="assistant", content="private", tool_calls=[
                dict(name="get_flight_status", arguments={"field": "private"})]),
        ])
        events = list(simulation_events(example))
        self.assertEqual(events, episode()[:2] + [dict(kind="end", seq=2, success=True)])
        self.owner.ingest(self.fit, GROUP, 0, events)
        stored = self.path.read_bytes()
        for data in (GROUP, self.fit, self.check, "private", "get_flight_status"):
            self.assertNotIn(data.encode(), stored)


if __name__ == "__main__":
    unittest.main()
