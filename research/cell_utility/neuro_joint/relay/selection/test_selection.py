import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,skipUnless

import numpy as np

from ..corpus import Corpus
from ..graph import sizes
from ..model import BYTES
from .fit import HERE, LAYOUTS, SEEDS, apply, candidates, choose, loss, reorder, sample_split, signatures, train
from .scoring import agreement, pairings, ranks, rho


class ControlTests(TestCase):
    def test_design(self):
        g = candidates()
        self.assertEqual(len({tuple(x) for x in g}),8)
        self.assertEqual({sizes(x) for x in g},{"8"})
        np.testing.assert_array_equal(g[0][g[1]],np.arange(8))
        self.assertAlmostEqual(rho([2,1,3],[3,4,2]),-1.)
        np.testing.assert_array_equal(ranks([3,2,2,0]),[4.,2.5,2.5,1.])
        np.testing.assert_allclose(agreement([[0,1,2],[0,1,2],[2,1,0]]),[1, -1, -1])
        self.assertEqual(choose(np.array([[2,1,4],[1,2,0]])),0)

    def test_partition(self):
        rng = np.random.default_rng(11)
        x = rng.normal(size=(3000,320)).astype(np.float32)
        data = Corpus(x.copy(),np.ones(3000),np.arange(3000)//3,np.arange(1000)%2,
                      np.empty(0),{})
        a,held,b = sample_split(data)
        self.assertEqual([len(a),len(held),len(b)],[1125,375,1500])
        self.assertFalse(set(data.ids[a])&set(data.ids[held]))
        self.assertFalse(set(data.ids[b])&set(data.ids[held]))
        self.assertEqual(loss(data,held,np.full(len(held),.5)),.25)
        order = reorder()
        self.assertTrue((order[:64]<64).all() and (order[64:]>=64).all())
        apply(data,order)
        np.testing.assert_array_equal(data.x,x[:,order])
        apply(data,np.argsort(order))
        np.testing.assert_array_equal(data.x,x)

    def test_uniform_risk(self):
        rows = np.zeros((3,10,10,2))
        rows[:,0,:,0] = .25
        rows[:,1,:,0] = .5
        pairs = pairings(rows,0)
        np.testing.assert_array_equal(pairs["numeric"]["brier"],0)
        self.assertAlmostEqual(pairs["mean"]["brier"][0],.25-.75/8)
        self.assertEqual(pairs["mean"],pairs["numeric_minus_mean"])

    def test_frozen(self):
        locked = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(locked["program"],signatures())
        for name in LAYOUTS:
            panel = locked["panels"][name]
            self.assertEqual(choose(np.array(panel["holdout"])),panel["selected"])
        costs = locked["cost"]
        self.assertEqual(costs["a"]["fits"],48)
        self.assertEqual(costs["b"]["fits"],54)
        self.assertEqual(costs["a"]["selection"],48*BYTES*locked["assignments"]["choose_A"]["steps"])
        jobs = locked["all_fits"]
        self.assertEqual(len(jobs),105)
        for seed in SEEDS:
            for stage in ("a","b"):
                rows = [v for k,v in jobs.items() if f"_{stage}_{seed}_" in k]
                self.assertEqual(len({j["order"] for j in rows}),1)
                self.assertEqual(len({j["initial"] for j in rows}),1)

    @skipUnless(os.environ.get("SELECTION_REBUILD"),"explicit full candidate refit")
    def test_fit(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(train(os.environ["SGD_TREE"],Path(tmp)),json.loads((HERE/"frozen.json").read_text()))
