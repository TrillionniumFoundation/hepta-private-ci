"""Coupled arithmetic, local Rust fixtures and aggregate-only publication checks."""
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import numpy as np

from attribution import retrain, study
from prefix import DOMAINS, Step, root


def example():
    sources = [root(["task", i]) for i in range(3)]
    steps = [Step(sources[i], root([i, teacher, slot]), teacher, True, (slot,) + (0,)*63,
                  1+slot if i else 0, False)
             for i in range(2) for teacher in ("gpt", "claude") for slot in range(2)]
    return steps, sources


class Readout(unittest.TestCase):
    def test_invalid_membership_and_features(self):
        data, roster = example()
        retrain.validate("airline", data, roster)
        for rows, ids in [(data, roster[:1]), (data, roster*2), ([], roster), (data*2, roster)]:
            with self.assertRaises(ValueError):
                retrain.validate("airline", rows, ids)
        for patch in (dict(x=(0,)*63), dict(x=(2,)*64), dict(teacher="o4"), dict(success=False),
                      dict(y=-1), dict(y=True)):
            with self.assertRaises(ValueError):
                retrain.validate("airline", [replace(data[0], **patch)], roster)

    def test_abstention_is_distinct_from_reply(self):
        scores = np.array([[0,0], [0,1], [1,0], [-1,-1]])
        self.assertEqual(retrain.winners(scores).tolist(), [-1,1,0,-1])

    def test_empty_or_negative_remaining_counts(self):
        matrix = np.zeros((80,65), dtype=np.int64)
        with self.assertRaises(ValueError):
            retrain.solve(matrix)
        matrix[64,64] = 1
        matrix[0,0] = -1
        with self.assertRaises(ValueError):
            retrain.solve(matrix)

    @unittest.skipUnless(os.getenv("CELL_BIN"), "Rust binaries required")
    def test_both_teachers_removed_and_absent_task_retained(self):
        data, roster = example()
        for domain in DOMAINS:
            engine = retrain.Native(Path(os.environ["CELL_BIN"]), domain)
            retrain.validate(domain, data, roster)
            full = {key:engine.statistics(batch, "original") for key,batch in retrain.parts(data).items()}
            actions = engine.remove(full, data, data, roster[0], roster)
            self.assertEqual(actions["candidate"].tolist(), [1,2]*4)
            unchanged = engine.remove(full, data, data, roster[-1], roster)
            # The pooled head has twice as many replies as either tool.
            # Within each route there is a true tie with the corresponding tool.
            self.assertEqual(unchanged["reference"].tolist(), [0]*8)
            self.assertEqual(unchanged["candidate"].tolist(), [-1]*8)
            self.assertEqual(engine.work["removed_rows"], 4)
            self.assertEqual(engine.work["matching_retrained_heads"], 6)
            self.assertEqual(engine.work["no_training_rows"], 1)
            with self.assertRaisesRegex(ValueError, "unregistered removal"):
                engine.remove(full, data, data, root("unknown"), roster)


class Effects(unittest.TestCase):
    before = ((F(1,10),F(1,20)), (F(1,5),F(1,10)))

    def test_nonlimiting_task_can_help_or_hurt(self):
        for delta in (F(1,50), -F(1,50)):
            out = study.effect(self.before, 1, delta, -delta)
            self.assertEqual(out["joint_margin"], 0)
            self.assertEqual(out["domain_margin"], delta)
            self.assertEqual(out["minimum_arm_change"], min(0,delta))
            self.assertEqual(out["task_accuracy"], delta*F(38,55))
            self.assertTrue(out["masked"])
            self.assertTrue(out["opposite_accuracy_signs"])

    def test_switch_and_strict_zero(self):
        out = study.effect(self.before, 1, F(2,25), 0)
        self.assertTrue(out["bottleneck_changed"])
        self.assertEqual(out["joint_margin"], F(3,100))
        self.assertFalse(out["pass_lost"])
        self.assertTrue(study.effect(self.before, 0, F(1,20), 0)["pass_lost"])
        zero = ((F(1,10),F(0)), self.before[1])
        self.assertTrue(study.effect(zero, 0, -F(1,20), 0)["pass_gained"])

    def test_all_four_margin_differences(self):
        # Two controls in the same affected domain move by the same amount.
        for domain, weight in enumerate((17,38)):
            for i in range(-20,21):
                delta = F(i,100)
                before = self.before
                actual = study.effect(before, domain, delta, 0)
                dropped = [x-delta*(domain == k) for k,pair in enumerate(before) for x in pair]
                self.assertEqual(actual["joint_margin"], F(1,20)-min(dropped))
                self.assertEqual(actual["minimum_arm_change"], min(delta,0))
                self.assertEqual(actual["task_accuracy"], delta*F(weight,55))

    def test_task_weight_is_not_step_weight(self):
        pred = np.array([1,1,1,0])
        target = np.array([1,1,1,1])
        self.assertEqual(study.accuracy(pred, target, [[0,1,2],[3]]), F(1,2))
        self.assertEqual(float((pred == target).mean()), .75)

    def test_aggregate_counts_and_privacy(self):
        item = json.loads((study.HERE / "results.json").read_bytes())
        self.assertEqual(item["panel"], study.PANEL)
        self.assertEqual(item["protocol"], study.PROTOCOL)
        original = json.loads((study.HERE.parent / "transfer_results.json").read_bytes())
        for k in study.MODELS:
            margins = []
            for d, floor in zip(DOMAINS, study.FLOORS, strict=True):
                means = original["summary"][d]["all"]["task_macro"]
                margin = means[k] - max(means["parent"], means["reference"]) - float(floor)
                margins.append(round(1e6 * margin, 3))
            self.assertEqual(item["models"][k]["domain_margins_ppm"], margins)
            self.assertEqual(item["models"][k]["full_margin_ppm"], min(margins))
        for k in ("credit_authorized", "reward_authorized", "consensus_work_admitted",
                  "adoption_authorized", "production_activation", "costs_measured"):
            self.assertIs(item[k], False)
        for name,n in (("airline",33), ("retail",76)):
            counters = item["work"][name]
            self.assertEqual(counters["matching_retrained_tasks"], n)
            self.assertEqual(counters["matching_retrained_heads"], n*3)
            self.assertEqual(counters["retrained_stat_calls"], n*3)
            self.assertEqual(counters["removed_replay_rows"], counters["retrained_replay_rows"])
            self.assertEqual(counters["shard_stat_rows"], counters["removed_rows"])
            # Each teacher step is retained n-1 times, in the pooled head and one route.
            self.assertEqual(counters["retrained_stat_rows"], 2*(n-1)*counters["removed_rows"])
            self.assertEqual(counters["removed_replay_rows"],
                             3*n*original["summary"][name]["all"]["steps"])
        for profile in item["models"].values():
            for name,n in (("airline",33), ("retail",76), ("overall",109)):
                block = profile[name]
                self.assertEqual(block["tasks"], n)
                for metric in study.MEASURES:
                    totals = block[metric]
                    self.assertEqual(sum(totals[k] for k in ("positive","negative","zero")), n)
                    self.assertEqual(set(totals), {"positive","negative","zero","mean_ppm"})
                self.assertEqual(block["minimum_arm_change"]["positive"],0)
                self.assertEqual(block["domain_margin"]["zero"] + block["masked"],
                                 block["joint_margin"]["zero"])
        def scan(obj):
            if isinstance(obj, dict):
                for k, value in obj.items():
                    self.assertTrue(k.isidentifier() and len(k) < 48)
                    scan(value)
            elif isinstance(obj, list):
                self.assertEqual(len(obj), 2)
                self.assertTrue(all(type(x) in (int,float) for x in obj))
            elif isinstance(obj, str):
                self.assertIn(obj, (study.PROTOCOL, study.PANEL, item["schema"], "Aborted"))
        scan(item)


if __name__ == "__main__":
    unittest.main()
