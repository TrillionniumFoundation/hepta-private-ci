from dataclasses import replace
import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..policy import Panel
from ..scarce.ownership import prepare, sample
from ..statistics.test_statistics import trial
from .study import EVIDENCE, holm, run, sign_test, summarize
from .train import (ARMS, SEEDS, decide, freeze, held_terms, leave_one, pair_forecast,
                    predict, prior_bank, private_rows, tables)


class GateTests(TestCase):
    def test_optimum_against_grid_and_closed_form(self):
        base = np.array([.7, .2, .6])
        predictions = np.array([[[.2, .8]], [[.6, .5]], [[.9, .1]]])
        y = np.array([1., 1., 0.])
        terms = held_terms(base, predictions, y)
        weights, delta = decide(np.stack([terms]*4))
        for j in range(2):
            line = predictions[:, 0, j] - base
            a = np.linspace(0, 1, 1001)
            curve = ((base + a[:, None]*line - y)**2).mean(axis=1)
            self.assertLessEqual(curve[0] + delta[0, j, 2], curve.min()+1e-12)
            self.assertEqual(weights[0, j, 0], float(curve[-1] < curve[0]))
            self.assertAlmostEqual(weights[0, j, 1], 1/(1+np.exp(32*(curve[-1]-curve[0]))))
        constant = np.zeros((4, 2, 1, 1))
        np.testing.assert_array_equal(decide(constant)[0], [[[0., .5, 0.]]])
        with self.assertRaises(ValueError):
            decide(constant[:-1])

    def test_pairing_and_holm(self):
        x = np.array([0., 1e-12, -1e-12, -1., -1., -1., -1., -1., 1.])
        self.assertEqual(sign_test(x), dict(wins=5, losses=1, ties=3, p=14/64))
        self.assertEqual(sign_test(np.zeros(4))["p"], 1.)
        np.testing.assert_allclose(holm([.03, .001, .02, .8]), [.06, .004, .06, .8])
        with self.assertRaises(ValueError):
            holm([.03, 1.1])

    def test_held_flip_preserves_own_predictions(self):
        data = [(trial(n, t), trial(n+1, t)) for n in (16, 38, 38) for t in range(4)]
        seed, mode = SEEDS[0], "balanced"
        group = prepare(data, mode, seed)
        sources, _ = tables(group.models, seed)
        i, local = next(private_rows(data, group, mode, seed))
        for j, (task, index) in enumerate(local.records):
            trials = list(local.validation)
            base = trials[index]
            y = base.y.copy()
            where = base.inputs.task == task
            y[where] = 1-y[where]
            trials[index] = Panel(base.inputs, y)
            flipped = replace(local, validation=tuple(trials))
            inputs = sample(local.validation, [local.records[j]]).inputs
            def prediction(receiver):
                f = leave_one(receiver, j)
                values = prior_bank(f.moments, f.tasks, sources[i])
                return pair_forecast(receiver.model, f.refit, values, inputs)
            for x, y in zip(prediction(local), prediction(flipped), strict=True):
                np.testing.assert_array_equal(x, y)
        duplicate = replace(local, records=(local.records[0],) + local.records)
        with self.assertRaises(ValueError):
            leave_one(duplicate, 0)

    def test_frozen_readout_and_cost(self):
        data = [(trial(n, t), trial(n+1, t)) for n in (16, 38, 38) for t in range(4)]
        policy = freeze(data, "fit_skew", SEEDS[1])
        table = trial(5, 1)
        y = predict(policy, 0, table.inputs)
        z = predict(policy, 0, Panel(table.inputs, 1-table.y).inputs)
        np.testing.assert_array_equal(y, z)
        base = y[:, :, ARMS.index("refit")]
        ward = y[:, :, ARMS.index("ward")]
        np.testing.assert_allclose(y[:, :, ARMS.index("half")], (base+ward)/2)
        np.testing.assert_allclose(y[:, :, ARMS.index("ward_continuous")],
                                   base+policy.weights[0, :, 0, 2]*(ward-base))
        self.assertEqual(policy.info["bytes"]["ward"], policy.info["bytes"]["random"])
        self.assertEqual(policy.info["bytes"]["ward"]["total"], 14523)

    def test_repeated_layouts_not_counted_as_new_tasks(self):
        base = np.full((17, 4, len(ARMS), 2), .3)
        base[:, :, ARMS.index("ward_continuous"), 0] -= .001
        a = np.zeros((16, 4, 4, 3))
        row = (base, a, a, np.full(16, 1/16))
        result, mask = summarize([row]*8)
        self.assertEqual(mask.shape, (8, 4))
        self.assertEqual(result["paired"]["refit"]["sign"]["wins"], 17)
        self.assertEqual(result["paired"]["refit"]["sign"]["p"], 2/2**17)
        np.testing.assert_allclose(result["paired"]["refit"]["brier_interval"], [-.001, -.001])

    def test_recorded_decisions(self):
        result = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(len(result["evidence"]), 9)
        all_ok = result["max_bytes"] <= 14523
        for name, observed in result["evidence"].items():
            key, d, g = name.split(".")
            cell = result["regimes"][key]["domains"][d][g]
            all_ok &= cell["within"]
            test = []
            for control in EVIDENCE:
                t = cell["paired"][control]
                self.assertEqual(t["sign"]["wins"]+t["sign"]["losses"]+t["sign"]["ties"],
                                 result["tasks"][d])
                test.append(t["brier"] < 0 and t["brier_interval"][1] < 0 and
                            t["hit"] >= -.005 and t["sign"]["adjusted"] <= .05)
            self.assertEqual(observed, all(test))
        self.assertEqual(result["passes"], all_ok)

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_complete_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
