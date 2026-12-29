"""Offline edge cases for the source filters. These records are synthetic."""
from unittest import TestCase, main

import history


class HistoryTests(TestCase):
    def setUp(self):
        self.source = dict(repo="owner/repo", branch="main", repository_id="1",
                           commits=[f"{i:040x}" for i in range(24)])
        self.run = dict(created_at="2026-12-29T07:00:00Z", updated_at="2026-12-29T07:01:00Z",
                        event="push", head_sha=self.source["commits"][0], head_branch="main",
                        repository=dict(id=1, full_name="owner/repo"), run_attempt=1,
                        status="completed", conclusion="failure", id=12, run_number=18, workflow_id=3)

    def record(self, **kwargs):
        return history.historical_run(self.run | kwargs, self.source, self.source["commits"][0])

    def test_time_and_identity(self):
        self.assertEqual(self.record()["y"], 1)
        self.assertEqual(self.record(conclusion="success")["y"], 0)
        for change in (dict(updated_at=history.CUTOFF), dict(created_at=history.CUTOFF),
                       dict(created_at="2026-12-29T07:02:00Z"), dict(event="pull_request"),
                       dict(run_attempt=2), dict(status="in_progress"), dict(head_branch="other"),
                       dict(head_sha="f"*40), dict(conclusion="cancelled"),
                       dict(repository=dict(id=2, full_name=self.source["repo"]))):
            self.assertIsNone(self.record(**change))

    def test_eligibility_ties_and_duplicate_sha(self):
        observations = []
        for workflow in [2, 1]:
            for i in range(8):
                observations.append(self.record() | dict(sha=self.source["commits"][i],
                                    workflow=workflow, run_id=100*workflow+i, run_number=8+i, y=workflow % 2))
        observations.append(self.record() | dict(workflow=2, run_id=210))
        candidates, chosen = history.reduce_streams(self.source, observations)
        self.assertEqual(len(candidates), 2)
        self.assertEqual(chosen["workflow"], 1)
        self.assertEqual(len(chosen["events"]), 8)
        self.assertIsNone(history.reduce_streams(self.source, observations[:7])[1])
        inactive = [e | dict(created_at="2026-11-29T07:00:00Z") for e in observations]
        self.assertIsNone(history.reduce_streams(self.source, inactive)[1])
        with self.assertRaises(ValueError):
            history.reduce_streams(self.source, observations + [observations[0]])


if __name__ == "__main__":
    main()
