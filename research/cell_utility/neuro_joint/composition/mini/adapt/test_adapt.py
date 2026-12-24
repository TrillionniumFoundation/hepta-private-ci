import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from ..horizon.cuts import contexts
from .study import BUDGETS, SEEDS, run, selection
from .weights import Donors, Policy, estimate, posterior, quadratic
from .wire import HEADER, Local, pack, unpack


HERE = Path(__file__).parent


def group(values):
    inputs = tuple(contexts((i,)*5) for i,_ in values)
    return Local(inputs,np.array([n for _,n in values]))


class Protocol(TestCase):
    def test_donor_recovery(self):
        data = group([(8,3),(0,9),(8,3),(63,584)])
        raw = pack(data)
        restored,price = unpack(raw)
        self.assertEqual(price["bytes"],19+7*3)
        self.assertEqual(price["singletons"],2)
        self.assertEqual(raw,pack(restored))
        first = HEADER.size
        duplicate = raw[:first]+raw[first:first+7]+raw[first:first+7]+raw[first+14:]
        for bad in (raw[:-1],raw+b"0",duplicate,raw[:-2]+b"\x00\x00",
                    raw[:first]+b"\xff\xff"+raw[first+2:]):
            with self.assertRaises(ValueError):
                unpack(bad)


class Adaptation(TestCase):
    def test_unique_prefix_optimum(self):
        for p in (np.zeros((0,2)), np.ones((4,2)), np.array([[.8,.1],[.7,.2],[.1,.3]]),
                  np.array([[.1,.9]]*8)):
            w = estimate(p)
            def score(x):
                return np.log(x*p[:,0]+(1-x)*p[:,1]).sum()-(x-.5)**2
            self.assertGreaterEqual(score(w)+1e-12,max(score(t) for t in np.linspace(0,1,101)))
            self.assertAlmostEqual(estimate(p[:,::-1]),1-w)
        self.assertEqual(estimate(np.zeros((0,2))),.5)
        with self.assertRaises(ValueError):
            estimate(np.array([[0,.2]]))

    def test_unlabeled_invariance(self):
        groups = (group([(8,1),(8,2),(0,3)]),group([(16,6),(16,8),(0,4)]))
        model = Donors.fit(groups)
        x = groups[0].inputs
        p = estimate(model.likelihoods(x))
        a,b = [Policy.calibrate(model,x,y,p).issue(x,model.read(x)) for y in
               (np.array([0,0,0]),np.array([4,4,4]))]
        for k in ("unlabeled","prior_only","equal","current","marginal","phase"):
            np.testing.assert_array_equal(a[k],b[k])
        self.assertFalse(np.array_equal(a["local"],b["local"]))
        posterior_values = posterior(model.likelihoods(x),p)
        self.assertTrue(((0<=posterior_values)&(posterior_values<=1)).all())

    def test_quadratic_fit(self):
        local = np.array([[.2,.8],[.8,.2],[.1,.9]])
        donor = 1-local
        y = np.array([1,1,0])
        value = quadratic(local,donor,y)
        def loss(a):
            return np.square(a*donor+(1-a)*local-np.eye(2)[y]).sum()
        self.assertLessEqual(loss(value),min(loss(t) for t in np.linspace(0,1,101))+1e-12)
        self.assertEqual(quadratic(local,local,y),0.)

    def test_task_cost(self):
        for d in ("airline","retail","telecom"):
            for s in SEEDS:
                choices = selection(d,list(range(16)),s)
                self.assertEqual(len(set(t for t,_ in choices)),16)
                self.assertTrue(all(0<=t<4 for _,t in choices))


class Audit(TestCase):
    def test_cold_baseline_and_novelty(self):
        r = json.loads((HERE/"results.json").read_text())
        self.assertEqual(r["forecasts"],3*len(BUDGETS)*len(SEEDS))
        previous = json.loads((HERE.parent/"suffix"/"results.json").read_text())
        for d,panels in r["results"].items():
            cold = panels["0"]["all"]["scores"]
            for name in ("unlabeled","fixed","labeled"):
                self.assertEqual(cold[name],cold["current"])
            for m,cohorts in panels.items():
                for g in ("input","target"):
                    old = previous["omitted"][d][g+"_combination"]
                    self.assertEqual(old["trials"],cohorts[g]["trials"])
            old = previous["omitted"][d]["all"]["scores"]["copy"]
            self.assertAlmostEqual(cold["copy"]["hit"],old["path"])

    @skipUnless(os.environ.get("MINI_TREE"),"pinned simulation archives required")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
