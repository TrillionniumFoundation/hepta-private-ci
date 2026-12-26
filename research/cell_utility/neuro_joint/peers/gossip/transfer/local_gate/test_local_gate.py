import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..policy import Panel
from ..scarce.ownership import prepare
from ..statistics.test_statistics import trial
from .certificate import Curve, certificate
from .study import EVIDENCE, decomposition, run, score
from .train import ARMS, METHODS, SEEDS, build, choose, freeze, predict


class CertificateTests(TestCase):
    def test_incompatible_fixed_blends(self):
        left, right = Curve(.25, .25, -.25), Curve(.5, .25, .25)
        for continuous in (True, False):
            cert = certificate(dict(left=left, right=right), continuous)
            self.assertIsNone(cert["intersection"])
            self.assertAlmostEqual(cert["minmax_low"], 1/16)
            self.assertAlmostEqual(cert["minmax_high"], 1/16)
            self.assertAlmostEqual(cert["witness"], .5)
            self.assertAlmostEqual(cert["intervals"]["left"][1], (.001/.25)**.5)
            self.assertAlmostEqual(cert["intervals"]["right"][0], 1-(.001/.25)**.5)

    def test_flat_and_interior_minima(self):
        flat = Curve(.15, 0., 0.)
        self.assertEqual(flat.interval(.15), [0., 1.])
        self.assertIsNone(flat.interval(.149))
        other = Curve(.2, .2, -.1)
        self.assertAlmostEqual(other.minimum_at(), .25)
        self.assertLess(other.reference(True), other.reference(False))
        result = certificate(dict(flat=flat, other=other), True)
        self.assertAlmostEqual(result["minmax_high"], 0.)
        lo, hi = result["intersection"]
        self.assertLess(lo, .25)
        self.assertGreater(hi, .25)
        with self.assertRaises(ValueError):
            Curve(.15, -.1, 0.)


class GateTests(TestCase):
    def test_reliability_and_ambiguous_terms(self):
        held = np.zeros((8,2,4,2))
        held[:,0] = .25
        held[:,1] = .125
        held[:,1,:,1] = -.125
        a, delta = choose(held)
        np.testing.assert_allclose(a[:,:,METHODS.index("reliable")], [[.75,.25]]*4)
        np.testing.assert_allclose(a[:,:,METHODS.index("logistic64")], a[:,:,METHODS.index("weighted")])
        np.testing.assert_allclose(delta[:,:,METHODS.index("half")], 0.)
        held[::2,1] *= -1
        a, _ = choose(held)
        np.testing.assert_allclose(a[:,:,METHODS.index("reliable")], .5)
        zero, _ = choose(held*0)
        np.testing.assert_allclose(zero[:,:,METHODS.index("continuous")], 0.)
        np.testing.assert_allclose(zero[:,:,METHODS.index("reliable")], .5)
        with self.assertRaises(ValueError):
            choose(held[:1])

    def test_task_order_and_quadratic_identity(self):
        rng = np.random.default_rng(783)
        p,q,y = rng.random((3,9,4,2))
        held = np.stack(((q-p)**2, (y-p)**2-(y-q)**2),axis=1)
        alpha,delta = choose(held)
        np.testing.assert_allclose(choose(held[::-1])[0], alpha)
        pred = p[...,None]+alpha*(q-p)[...,None]
        shift = ((pred-y[...,None])**2 - (((p+q)/2-y)**2)[...,None]).mean(axis=0)
        np.testing.assert_allclose(shift,delta,atol=1e-14)
        cost, gain = np.moveaxis(decomposition(*held.mean(axis=0),alpha), -1, 0)
        np.testing.assert_allclose(cost-gain, delta, atol=1e-14)

    def test_held_labels_do_not_change_protocol(self):
        records = [(trial(n,t),trial(n+1,t)) for n in (16,38,38) for t in range(4)]
        flipped = [(x, Panel(y.inputs, 1-y.y)) for x,y in records]
        seed = SEEDS[0]
        a,b = [prepare(data, "fit_skew",seed) for data in (records, flipped)]
        self.assertNotEqual(a.packets,b.packets)  # Local moments change.
        left,p1 = build(a.models,seed)
        right,p2 = build(b.models,seed)
        self.assertEqual(p1,p2)
        for x,y in zip(left, right, strict=True):
            for l,r in zip(x,y,strict=True):
                for j,k in zip(l,r,strict=True):
                    np.testing.assert_array_equal(j[0],k[0])
                    np.testing.assert_array_equal(j[1],k[1])

    def test_frozen_outputs_and_net(self):
        records = [(trial(n,t),trial(n+1,t)) for n in (16,38,38) for t in range(4)]
        policy = freeze(records, "fit_skew", SEEDS[1])
        tests = [trial(17,t) for t in range(4)]
        first = tests[0]
        raw, _ = predict(policy, 0, first.inputs)
        other,_ = predict(policy, 0, Panel(first.inputs,1-first.y).inputs)
        np.testing.assert_array_equal(raw, other)
        np.testing.assert_allclose(raw[:,:,ARMS.index("ward_half")],
                                   (raw[:,:,0]+raw[:,:,ARMS.index("ward_pure")])/2)
        data, terms, net = score(policy, 0, tests)
        self.assertEqual(terms.shape, (17,4,2))
        self.assertEqual(net.shape, (17,4,len(METHODS),2))
        self.assertEqual(data.shape, (17,4,len(ARMS),2))

    def test_recorded_decisions(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_text())
        curves = {}
        self.assertEqual(len(doc["evidence"]), 9)
        for name, flag in doc["evidence"].items():
            mode,d,g = name.split(".")
            row = doc["regimes"][mode]["domains"][d][g]
            curves[name] = Curve(**row["curve"])
            tests = [row["paired"][k] for k in EVIDENCE]
            self.assertEqual(flag, all(t["brier"] < 0 and t["brier_interval"][1] < 0
                                      and t["sign"]["adjusted"] <= .05 and t["hit"] >= -.005
                                      for t in tests))
            for item in row["net"].values():
                self.assertAlmostEqual(item["cost"]-item["alignment"], item["score"]["brier"])
        for k in ("fixed","oracle"):
            self.assertEqual(doc[k],certificate(curves, k=="oracle"))

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_full_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
