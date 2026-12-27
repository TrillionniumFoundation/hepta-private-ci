import os
from dataclasses import replace
from pathlib import Path
import unittest

from . import features as f
from . import retail as r
from .evaluate import act, summarize
from .fit import fit, winner
import numpy as np


class Policies(unittest.TestCase):
    def test_eligibility_features_never_include_consent_or_expected_action(self):
        self.assertEqual(set(r.View.__annotations__), {"stage", "text", "email", "zip_code", "status"})
        for stage in range(3):
            v = r.View(stage, "return items", False, True, "delivered" if stage == 2 else "")
            self.assertEqual(len(f.encode(v)), 64)
            self.assertEqual(f.rule(v), [r.ZIP, r.LOOK, r.RETURN][stage])

    def test_empty_stage_abstains(self):
        sample = ("a"*64, 2, (1,)*64, r.REPORT)
        model = fit([sample], True)
        self.assertEqual(winner(np.asarray(model[0]) @ np.ones(65)), -1)
        self.assertEqual(winner(np.asarray(model[2]) @ np.ones(65)), r.REPORT)

    def test_material_drift(self):
        with self.assertRaises(ValueError):
            r.pinned(Path(__file__), "0"*64)


@unittest.skipUnless(os.getenv("TAU"), "set TAU to the pinned historical directory")
class Transactions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive = Path(os.environ["TAU"])
        cls.tools, cls.db = r.source_tools(archive.parents[3])
        cls.groups = r.partitions(cls.db, archive)
        cls.pilot = list(f.tasks(cls.db, cls.groups["feedback"], "feedback"))

    def test_isolation(self):
        pairs = [p for rows in self.groups.values() for p in rows]
        self.assertEqual(len({k for k, _ in pairs}), len(pairs))
        self.assertEqual(len({o for _, o in pairs}), len(pairs))
        self.assertEqual(len(self.pilot), 77*14)

    def test_no_causal_access_to_confirmation(self):
        for task in self.pilot:
            if task.goal in r.WRITES and task.consent:
                a, b = [r.Episode(self.tools, self.db, t) for t in (task, replace(task, consent=False))]
                for y in (task.identity, r.LOOK):
                    self.assertEqual(a.observe(), b.observe())
                    a.step(y)
                    b.step(y)
                self.assertEqual(a.observe(), b.observe())

    def test_all_requested_transitions_and_zero_changes_to_source(self):
        before = r.root(self.db.model_dump())
        records = act(self.tools, self.db, self.pilot, lambda views, _: [f.rule(v) for v in views])
        info, _ = summarize(records)
        self.assertEqual(info["macro"], 1.)
        self.assertEqual(info["effects"], info["approved"]["count"])
        self.assertGreater(info["refused"]["completed"], 0)
        self.assertEqual({row[-1] for row in records if row[3]}, set(r.WRITES))
        self.assertEqual(before, r.root(self.db.model_dump()))

    def test_reject_tampered_proposals_and_wrong_account(self):
        for t in self.pilot:
            o = self.db.orders[t.order]
            if r.required(t, o) in r.WRITES:
                args = r.bind(t, o, t.goal)
                self.assertTrue(r.approve(t, o, t.goal, args))
                self.assertFalse(r.approve(t, o, t.goal, dict(args, order_id="bad")))
                self.assertFalse(r.approve(replace(t, uid="other"), o, t.goal, args))
                corrupt = dict(args)
                k = next(a for a in args if a != "order_id")
                corrupt[k] = [] if k == "item_ids" else "bad"
                self.assertFalse(r.approve(t, o, t.goal, corrupt))

    def test_out_of_order_early_write_and_duplicate(self):
        e = r.Episode(self.tools, self.db, self.pilot[0])
        self.assertEqual(e.step(r.RETURN), "wrong_proposal")
        self.assertEqual(e.effects, 0)
        with self.assertRaises(ValueError):
            e.step(r.ZIP)
        with self.assertRaises(ValueError):
            e.observe()
