import json
import os
from pathlib import Path
from unittest import TestCase, skipUnless

import numpy as np

from ..local_gate.certificate import Curve, certificate
from .risks import GRID, bounds, good, grid_hits, minimize, reference
from .study import DRAWS, batches, run


class StabilityTests(TestCase):
    def test_original_bisection_versus_closed_form(self):
        rng = np.random.default_rng(881)
        x = rng.random((10,7,3))
        x[...,0] = .5
        x[...,1] *= .2
        x[...,2] = (x[...,2]-.5)*.5
        x[:,0] = [.2,0.,0.]
        x[:,1] = [.3,0.,-.1]
        for continuous in (True,False):
            value, _, ok, _, _, _ = minimize(x,continuous)
            l,r,_ = bounds(x,reference(x,continuous),.001)
            for i,cases in enumerate(x):
                original = certificate({j:Curve(*row) for j,row in enumerate(cases)}, continuous)
                self.assertAlmostEqual(value[i],original["minmax_high"],places=11)
                self.assertEqual(ok[i],original["intersection"] is not None)
                for j,(lo,hi) in original["intervals"].items():
                    np.testing.assert_allclose([l[i,j],r[i,j]],[lo,hi],atol=1e-12,rtol=0)

    def test_grid_plateaus_ties_and_heterogeneous_task_size(self):
        rng = np.random.default_rng(871)
        ids = np.array([0,0,0,1,1,2])
        y = np.array([0,1,1,0,1,0])
        p = np.array([0.,1.,.5,.5+1e-12,.5-1e-12,.5])
        q = rng.random((len(p),4))
        q[:,0] = 1-p
        q[:,1] = p
        d = q-p[:,None]
        scores = grid_hits(p,d,y,ids)
        direct = good(p[:,None,None]+d[:,:,None]*GRID,y[:,None,None])
        expected = np.stack([direct[ids==i].mean(axis=0) for i in range(3)]).mean(axis=0)
        np.testing.assert_allclose(scores,expected,rtol=0,atol=1e-12)

    def test_same_identities_in_every_group(self):
        rng = np.random.default_rng(88)
        curves = {}
        for d,n in (("airline",17),("retail",38),("telecom",38)):
            x = rng.random((8,4,n,3))
            for pref,suffix in (("balanced","equal"),("fit_skew","equal"),("fit_skew","small")):
                curves[f"{pref}.{d}.{suffix}"] = x.copy()
        samples = batches(curves)
        self.assertEqual(samples["delete_task"].shape,(93,9,3))
        self.assertEqual(samples["resample_both"].shape,(DRAWS,9,3))
        for rows in samples.values():
            np.testing.assert_allclose(rows[:,::3], rows[:,1::3], rtol=0,atol=1e-13)
            np.testing.assert_allclose(rows[:,::3], rows[:,2::3], rtol=0,atol=1e-13)

    def test_recorded_original(self):
        record = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertLess(record["maximum_component_error"],1e-12)
        self.assertEqual(record["bytes"]["total"],14523)
        for name in ("fixed","oracle"):
            x = record["curves"][name]
            self.assertLess(x["reference"]["maximum_replay_error"],1e-11)
            self.assertEqual(x["stress"]["resample_tasks"]["count"],4000)
        self.assertEqual(record["grid"]["deployments"]["cases"],32)

    @skipUnless(os.environ.get("MINI_TREE"), "pinned public archive required")
    def test_rebuild(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),
                         json.loads(Path(__file__).with_name("results.json").read_text()))
