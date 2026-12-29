"""Synthetic, offline boundary fixtures. No real outcome queries."""
from unittest import TestCase, main
from unittest.mock import patch, Mock
from urllib.parse import urlparse, parse_qs
import json

import window as w

REPO = next(iter(w._sources))
BRANCH, FLOW = w._sources[REPO]
SOURCE = dict(repo=REPO, branch=BRANCH, workflow=FLOW)
INTERIM = "2026-12-29T10:00:00Z"


def item(n, **changes):
    return dict(repository=dict(full_name=REPO, id=int(w._ids[REPO])), event="push", workflow_id=FLOW,
                head_branch=BRANCH, head_sha=f"{n:040x}", id=1000 + n, run_number=n,
                run_attempt=1, created_at=w.START, updated_at="2026-12-29T09:20:01Z",
                status="completed", conclusion="success") | changes


def pages(*rows):
    return [dict(page=i // 50 + 1, total_count=len(rows), workflow_runs=list(rows[i:i+50]))
            for i in range(0, max(1, len(rows)), 50)]


def result(*rows, at=INTERIM, **kwargs):
    return w.evaluate(SOURCE, pages(*rows), at, **kwargs)


class Window(TestCase):
    def test_window_and_urls(self):
        q = parse_qs(urlparse(w.page_url(SOURCE)).query)
        self.assertEqual(q, dict(branch=[BRANCH], event=["push"], per_page=["50"], page=["1"],
                                 created=[w.START + "..2026-12-30T08:59:59Z"]))
        self.assertTrue(w.attempt_url(SOURCE, 12).endswith("/runs/12/attempts/1"))
        self.assertEqual(result()["status"], "pending")
        self.assertEqual(result(at=w.END)["status"], "empty")
        self.assertEqual(result(item(1))["y"], 0)
        self.assertTrue(result(item(1))["interim"])
        self.assertFalse(result(item(1), at=w.CUTOFF)["interim"])
        self.assertEqual(result(item(1, created_at=w.END, updated_at=w.END), at=w.CUTOFF)["reason"],
                         "outside_window")
        self.assertEqual(result(item(1, created_at="2026-12-29T08:59:59Z"))["reason"], "outside_window")
        self.assertEqual(result(item(1, updated_at=w.CUTOFF), at=w.CUTOFF)["reason"],
                         "late_or_uncertain_completion")
        self.assertEqual(result(item(1, updated_at=w.END), at=w.CUTOFF)["status"], "observed")

    def test_order_and_skips(self):
        # Tied timestamps must sort by run ID, not by page arrival or completion.
        out = result(item(3), item(2, conclusion="failure"), item(1, conclusion="cancelled"))
        self.assertEqual((out["y"], out["run"]["run_id"], len(out["skipped"])), (1, 1002, 1))
        earlier = item(2, conclusion="failure")
        later = item(1, created_at="2026-12-29T09:01:00Z")
        self.assertEqual(result(later, earlier)["y"], 1)
        self.assertEqual(result(item(1, conclusion="timed_out"), at=w.END)["reason"], "only_nonbinary")

    def test_pending_and_unknown_block_next(self):
        first = item(1, status="in_progress", conclusion=None)
        self.assertEqual(result(first, item(2))["status"], "pending")
        self.assertEqual(result(first, item(2), at=w.CUTOFF)["reason"], "incomplete_at_cutoff")
        for changes in (dict(conclusion="other"), dict(conclusion=None), dict(status="queued"),
                        dict(event="pull_request"), dict(head_branch="wrong"), dict(repository=None),
                        dict(workflow_id=1234567890), dict(id=True), dict(head_sha="missing"),
                        dict(created_at="2026-13-30T09:00:00Z"), dict(updated_at="2026-12-29T08:59:59Z"),
                        dict(updated_at="2026-12-29T10:00:01Z")):
            out = result(item(1, **changes), item(2))
            self.assertEqual((out["status"], out["y"]), ("unknown", None))

    def test_reruns(self):
        rerun = item(1, run_attempt=2, updated_at="2026-12-29T09:30:00Z")
        self.assertEqual(result(rerun, item(2))["need_attempt"], 1001)
        out = result(rerun, item(2), attempts={"1001": item(1, conclusion="failure")})
        self.assertEqual((out["y"], out["run"]["attempt"]), (1, 1))
        for bad in [item(2), rerun, item(1, head_sha="f" * 40), {"error": "unavailable"}]:
            self.assertEqual(result(rerun, item(2), attempts={1001:bad})["status"], "unknown")

    def test_pages(self):
        p = pages(*(item(i) for i in range(51, 0, -1)))
        self.assertEqual(w.evaluate(SOURCE, p, INTERIM)["run"]["run_id"], 1001)
        for bad in [[], p[:1], p[::-1], [p[0], p[1] | {"total_count": 52}], [dict(error="HTTP")],
                    [p[0] | {"total_count": 1000}], [p[0], p[1] | {"workflow_runs":[] }]]:
            self.assertEqual(w.evaluate(SOURCE, bad, INTERIM)["status"], "unknown")
        self.assertEqual(result(item(1),item(1))["reason"], "duplicated_run")

    def test_disappearance_and_changes(self):
        old = result(item(1), item(2))
        self.assertEqual(result(item(2), prior=old)["reason"], "previous_run_missing")
        self.assertEqual(result(item(1), item(2, head_sha="e"*40), prior=old)["reason"],
                         "previous_identity_changed")
        self.assertEqual(result(item(1, conclusion="failure"), item(2), prior=old)["reason"],
                         "previous_fact_changed")
        self.assertEqual(result(item(1), item(2), prior=result(item(2)))["reason"], "first_result_changed")

    def test_minimal_records(self):
        r = item(1, actor="private", display_title="private", logs_url="private")
        self.assertNotIn("private", json.dumps(result(r)))
        self.assertNotIn("private", json.dumps(result(item(1, conclusion="private"))))

    def test_get_adapter(self):
        fake = Mock(side_effect=[pages(item(1, run_attempt=2))[0], item(1, conclusion="failure")])
        with patch.object(w, "_utc", return_value="2026-12-29T08:59:59Z"):
            self.assertEqual(w.collect(SOURCE, fake)["reason"], "not_started")
            fake.assert_not_called()
        with patch.object(w, "_utc", return_value=INTERIM):
            self.assertEqual(w.collect(SOURCE, fake)["y"], 1)
            self.assertEqual(fake.call_count, 2)
            fake.side_effect = RuntimeError("no user-visible details")
            self.assertEqual(w.collect(SOURCE, fake)["reason"], "interface_error")


if __name__ == "__main__":
    main()
