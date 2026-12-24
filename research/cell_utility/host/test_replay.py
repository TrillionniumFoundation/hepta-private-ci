"""Mixed-purpose host callbacks and reproducible historical replay checks."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from host import Controller, LEARN, SHADOW, Suggestion
from host.replay import HERE, PANEL
from prefix import root
import stream_owner as stream


class HostReplayTests(unittest.TestCase):
    def test_advice_precedes_observed_action_and_never_supplies_training_label(self):
        with tempfile.TemporaryDirectory() as tmp, closing(
                Controller(Path(tmp) / "retail", "retail", create=True, clock=lambda: 1)) as local:
            source = root("retail-fixture")
            learn = local.grant(source, LEARN, until=20, approved=True)
            shadow = local.grant(source, SHADOW, until=20, approved=True)
            path = [dict(seq=0, kind="user", cues=["order"]),
                    dict(seq=1, kind="assistant", action="get_order_details", parallel=False),
                    dict(seq=2, kind="tool"),
                    dict(seq=3, kind="assistant", action="reply", parallel=False)]
            first = local.start(source, root("parent"), 0, learn=learn)
            for item in path:
                self.assertIsNone(first.push(item))
            self.assertEqual(first.finish(success=True), "learned")
            version = local.version(source, shadow)
            mixed = local.start(source, root("second"), 0, learn=learn, shadow=shadow, expected=version)
            self.assertEqual(mixed.push(path[0]), Suggestion("get_order_details", 0, version))
            self.assertIsNone(mixed.push(path[1]))
            self.assertEqual(mixed.push(path[2]), Suggestion("reply", 2, version))
            different = dict(path[-1], action="cancel_pending_order")
            self.assertIsNone(mixed.push(different))
            self.assertEqual(local.version(source, shadow), version)
            self.assertEqual(mixed.finish(success=True), "learned")
            self.assertNotEqual(local.version(source, shadow), version)
            end = dict(seq=4, kind="end", success=True)
            _, parent = stream.accumulate("retail", [*path, end])
            _, actual = stream.accumulate("retail", [*path[:-1], different, end])
            self.assertTrue((local._store._read()[2] == parent + actual).all())

    def test_recorded_totals_match_original_stream_and_sources(self):
        report = json.loads((HERE / "replay_results.json").read_bytes())
        prior = json.loads((HERE.parent / "stream_results.json").read_bytes())
        self.assertEqual(report["historical_panel"], PANEL)
        self.assertEqual(report["frozen"], prior["frozen"])
        for name, value in report["sources"].items():
            self.assertEqual(value, sha256((HERE / name).read_bytes()).hexdigest())
        for domain, item in report["domains"].items():
            counts = item["counts"]
            reference = prior["domains"][domain]
            for label in ("learned", "failed"):
                self.assertEqual(counts[label], reference["counts"][label])
            self.assertEqual(counts["training_steps"], reference["rows"])
            self.assertEqual(counts["withdrawn_steps"], reference["withdrawn_rows"])
            self.assertEqual(counts["observed"], 4 * counts["historical_groups"])
            self.assertLessEqual(counts["historical_decisions_matched"], counts["shadow_suggestions"])
