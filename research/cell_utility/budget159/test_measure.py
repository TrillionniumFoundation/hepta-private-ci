from fractions import Fraction as F
from hashlib import sha256
import json
import unittest
import numpy as np
from .measure import empirical, HERE


class Replay(unittest.TestCase):
    def test_mixture_tail(self):
        rows = [dict(payoff={-2:F(1,20),1:F(19,20)},mean=F(17,20),calls=3),
                dict(payoff={0:F(1)},mean=0,calls=1)]
        result = empirical(rows,np.array([[1.,0.],[0.,1.],[.5,.5]]))
        np.testing.assert_allclose(result["pooled_CVaR95"],[2,0,1],atol=1e-14)
        np.testing.assert_allclose(result["J"],[.32,-.01,.155])

    def test_bindings(self):
        data = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(data["seed_hex"],(HERE/"seed.txt").read_text().strip())
        for name,h in data["code"].items():
            self.assertEqual(sha256((HERE/name).read_bytes()).hexdigest(),h)
        self.assertTrue(data["primary_pass"])
        self.assertEqual(data["new_real_users"],0)
        fresh = data["panels"]["fresh"]
        self.assertEqual((fresh["worlds"],fresh["unique"],fresh["overlap_prior"]),(64,64,0))
        for panel in data["panels"].values():
            for r in panel["laws"].values():
                for arm,pair in r["comparison"].items():
                    self.assertTrue(all(pair["gates"][arm+"_cut_vs_"+arm].values()))
                    for k in ("mean_down","J_down","pooled_CVaR95_up","calls_up"):
                        self.assertEqual(pair["paired"].get(k,0),0)
                    for k,s in pair["difference"].items():
                        delta = r["point"][arm+"_cut"][k]-r["point"][arm][k]
                        self.assertAlmostEqual(delta,s["display"],places=13)
        for law in fresh["laws"].values():
            self.assertEqual(law["comparison"]["e6"]["paired"]["calls_down"],22)
            for name in ("direct_raw","adam_raw"):
                self.assertFalse(law["comparison"][name]["gates"][name+"_cut_vs_e6"]["calls"])
