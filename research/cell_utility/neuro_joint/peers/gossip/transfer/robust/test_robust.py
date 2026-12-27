import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..directions.reduce import slots
from ..policy import Inputs, Panel
from .experiment import ARM, LAYOUTS, assignments
from .partitions import (DOMAINS, SCENARIOS, SEEDS, allocate, extract, owners,
                         permutations, receivers)
from .study import run, summarize


def panel(n, trial):
    # Two visible rows per task. Distinct action histories coarsen to two slots.
    keys = []
    for t in range(n):
        for second in (0, 1):
            bits = [0]*64
            bits[0] = bits[2] = second
            bits[20+trial] = 1
            bits[30+t%12] = 1
            keys.append(bytes(bits))
    x = Inputs(tuple(keys), np.tile([0, 40], n), np.repeat(np.arange(n), 2), n)
    return Panel(x, (x.task + trial) % 2)


class TaskOwnership(TestCase):
    def test_set_and_trial_inventory(self):
        for n in (16, 17, 38):
            orders, heavy = permutations(SEEDS[0], 0, (n, n))
            for mode in SCENARIOS:
                counts = np.zeros((n, 4), dtype=int)
                degree = np.zeros(n, dtype=int)
                plan = allocate(mode, orders[0], heavy)
                self.assertEqual(len(plan), 16)
                for ids, chosen in plan:
                    counts[np.ix_(ids, chosen)] += 1
                    degree[ids] += 1
                np.testing.assert_array_equal(counts, np.ones((n, 4)))
                np.testing.assert_array_equal(degree, np.full(n, 1 if mode == "exclusive" else 4))
                if mode == "skew":
                    self.assertEqual(sorted(len(t) for t, _ in plan), [1]*12+[n-3]*4)

    def test_reordered_task_ids_and_trials_are_preserved(self):
        trials = tuple(panel(20, j) for j in range(4))
        tasks = np.array([11, 2, 6])
        chosen = (3, 0, 1, 2)
        extracted = extract(trials, tasks, chosen)
        self.assertEqual(extracted.inputs.n, 12)
        for k, task in enumerate(tasks):
            for pos, trial in enumerate(chosen):
                mask = extracted.inputs.task == 4*k + pos
                np.testing.assert_array_equal(extracted.y[mask], np.full(2, (task + trial)%2))
                for i in np.flatnonzero(mask):
                    self.assertEqual(extracted.inputs.raw[i][20+trial], 1)

    def test_pooled_counts_preserved_and_duplicates_are_explicit(self):
        training = [(panel(n, j), panel(n+1, j)) for n in (16, 38, 38) for j in range(4)]
        pooled = {}
        for mode in (*SCENARIOS, "repeat"):
            group = owners(training, mode, SEEDS[0])
            pooled[mode] = np.stack([slots(m) for m in group.models]).sum(axis=0)
            for d, domain in enumerate(DOMAINS):
                expected = group.coverage[domain]["fit"]["endpoint_tasks"]
                self.assertEqual(group.tasks[receivers(d), 0].tolist(), expected)
            if mode == "repeat":
                self.assertEqual(group.packets, group.packets[:12]*4)
        for mode in SCENARIOS:
            np.testing.assert_array_equal(pooled["repeat"], 4*pooled[mode])

    def test_layouts_use_only_logical_slots(self):
        for seed in SEEDS:
            layouts = assignments(seed)
            self.assertEqual(len(layouts), 4)
            np.testing.assert_array_equal(layouts[0], np.arange(48))
            self.assertEqual(len({tuple(x) for x in layouts}), 4)
            for item in layouts:
                np.testing.assert_array_equal(np.sort(item), np.arange(48))


class InferenceTests(TestCase):
    def test_deployment_sd_and_intervals_keep_task_axis(self):
        batch = np.zeros((2, 8, LAYOUTS, len(ARM), 2))
        batch[:, :, :, 1, 0] = np.array([-.001, .001, .002, -.002])
        summary, passes = summarize(batch, ARM)
        self.assertEqual(summary["sensitivity"]["passes"], 6)
        self.assertEqual(passes.shape, (2, LAYOUTS))
        self.assertEqual(summary["sensitivity"]["assignment_sd"], [0., 0.])
        self.assertEqual(summary["paired"]["full"]["brier_interval"], [0., 0.])
        self.assertGreater(summary["sensitivity"]["mean_square_layout_sd"][0], 0.)

    def test_archived_coverage_and_live_rounds(self):
        result = json.loads(Path(__file__).with_name("results.json").read_bytes())
        for key, scenario in result["scenarios"].items():
            if key != "repeat":
                self.assertEqual(len(scenario["assignments"]), 8)
                live = scenario["assignments"][0]["live"]
                self.assertEqual(live["processes"], 48)
                self.assertEqual(live["frames"], 6*94)
                self.assertLess(live["max_difference"], 1e-12)
            for info in scenario["assignments"]:
                coverage = list(info["coverage"].values())
                self.assertEqual(sum(row["fit"]["actions"] for row in coverage), 7337)
                self.assertEqual(sum(row["validation"]["actions"] for row in coverage), 7338)
        self.assertLess(result["scenarios"]["repeat"]["assignments"][0]["copy_ridge_error"], 1e-6)

    @skipUnless(os.environ.get("MINI_TREE"), "requires public pinned archive")
    def test_rebuild(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(run(os.environ["MINI_TREE"]), expected)
