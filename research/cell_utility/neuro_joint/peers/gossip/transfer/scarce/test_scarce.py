import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..policy import Inputs, Panel, fit
from ..selector import decode
from .experiment import ARMS, RAW, switches
from .ownership import (REGIMES, SEEDS, allocation, prepare, private_packet, sample,
                        validation_weights)
from .study import run


def fake(n, trial):
    ids = np.repeat(np.arange(n), 1+trial)
    keys = []
    for j in ids:
        bits = [0]*64
        bits[0] = bits[2] = int(j%2)
        bits[20+trial] = 1
        keys.append(bytes(bits))
    p = Inputs(tuple(keys), (ids % 2)*40, ids, n)
    return Panel(p, (ids+trial) % 2)


class AllocationTests(TestCase):
    def test_same_population_and_owner(self):
        for d, (nf, nv) in enumerate(((16, 17), (38, 38), (38, 38))):
            for seed in SEEDS:
                for phase, n in enumerate((nf, nv)):
                    reference = [(k, t) for k in range(n) for t in range(4)]
                    for mode in REGIMES:
                        plans, idx = allocation(mode, seed, d, phase, n)
                        self.assertEqual(sorted(x for plan in plans for x in plan), reference)
                        sizes = sorted(map(len, plans))
                        if mode == "balanced" or (mode == "fit_skew" and phase):
                            self.assertLessEqual(sizes[-1]-sizes[0], 1)
                        elif mode == "missing" and phase:
                            self.assertEqual(sizes, [0]*8 + [1]*7 + [4*n - 7])
                        else:
                            self.assertEqual(sizes, [1]*15 + [4*n - 15])
                        if mode == "both":
                            self.assertEqual(len({k for k, _ in plans[idx]}), n)
                            small = {plan[0][0] for i, plan in enumerate(plans) if i != idx}
                            self.assertEqual(len(small), 15)

    def test_validation_task_mass_with_uneven_trial_ownership(self):
        trials = [fake(17, t) for t in range(4)]
        cases = [(0, 0), (0, 1), (0, 2), (1, 3)]
        bundle = sample(trials, cases)
        w = validation_weights(bundle, cases)
        trial_mass = np.bincount(bundle.inputs.task, weights=w)
        np.testing.assert_allclose(trial_mass, [1/6, 1/6, 1/6, 1/2])
        self.assertAlmostEqual(w.sum(), 1.)

    def test_no_validation_has_no_target_information(self):
        model = fit(fake(16, 0))
        prior, u, b = decode(private_packet(model, None, []))
        np.testing.assert_array_equal(prior, model.prior)
        self.assertFalse(u.any() or b.any())
        with self.assertRaises(ValueError):
            private_packet(model, fake(16, 0), [])

    def test_only_local_validation_changes_after_concentrating_fit(self):
        training = [(fake(n, trial), fake(n+1, trial)) for n in (16, 38, 38) for trial in range(4)]
        a, b, c = (prepare(training, mode, SEEDS[0]) for mode in REGIMES[1:])
        self.assertEqual((c.validation_tasks == 0).sum(), 24)
        self.assertEqual((c.validation_tasks == 1).sum(), 21)
        for other in (b, c):
            for x, y in zip(a.models, other.models, strict=True):
                self.assertEqual(x.counts, y.counts)
                self.assertEqual(x.positive, y.positive)
                np.testing.assert_array_equal(x.prior, y.prior)
        for i in np.flatnonzero(c.validation_tasks == 0):
            self.assertIs(c.refits[i], c.models[i])


class PolicyTests(TestCase):
    def test_frozen_disablement_and_shrinkage(self):
        rng = np.random.default_rng(391)
        raw = rng.random((11, 4, len(RAW)))
        refit = rng.random(11)
        share, solo = raw[:, :, RAW.index("axis")], raw[:, :, RAW.index("solo")]
        for v in (0, 1, 2, 38):
            out = switches(raw, refit, v)
            self.assertEqual(out.shape, (11, 4, len(ARMS)))
            np.testing.assert_array_equal(out[:, :, ARMS.index("off")], solo if v < 2 else share)
            expected = np.broadcast_to(refit[:, None], share.shape) if v < 2 else share
            np.testing.assert_array_equal(out[:, :, ARMS.index("off_refit")], expected)
            np.testing.assert_allclose(out[:, :, ARMS.index("smooth")], (v*share+solo)/(v+1))
            np.testing.assert_allclose(out[:, :, ARMS.index("smooth_refit")], (v*share+refit[:,None])/(v+1))
        with self.assertRaises(ValueError):
            switches(raw, refit, -1)

    def test_live_replay_and_missing_control(self):
        record = json.loads(Path(__file__).with_name("results.json").read_text())
        for regime in record["regimes"].values():
            receipt = regime["assignments"][0]["live"]
            self.assertEqual(receipt["processes"], 48)
            self.assertLessEqual(receipt["max_difference"], 1e-12)
        for d in record["regimes"]["missing"]["domains"].values():
            controls = d["missing"]["metrics"]
            for name in ("full", "axis", "ward", "random", "refit", "smooth", "off"):
                self.assertEqual(controls[name], controls["solo"])

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
