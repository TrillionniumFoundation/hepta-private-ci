import json
from pathlib import Path
import unittest

import numpy as np

from .online import play,sparse,soft


class Sharing(unittest.TestCase):
    @staticmethod
    def random(seed=42):
        rng = np.random.default_rng(seed)
        return [[(rng.integers(0,3,(7,12))/2,rng.integers(0,2,7)) for _ in range(8)]
                for _ in range(20)]

    def test_causality(self):
        original = self.random()
        modified = self.random()
        modified[5] = [(x,1-y) for x,y in modified[5]]
        a,b = [play(t,1,True)[2] for t in (original,modified)]
        np.testing.assert_array_equal(a[:6],b[:6])
        self.assertGreater(np.abs(np.asarray(a[6])-np.asarray(b[6])).max(),0)

    def test_no_cross_user_before_exchange(self):
        tasks = self.random()
        alt = self.random()
        x,y = alt[2][3]
        alt[2][3] = x,1-y
        a,b = [np.asarray(play(t,8,True)[2]) for t in (tasks,alt)]
        idx = [0,1,2,4,5,6,7]
        np.testing.assert_array_equal(a[:8,idx],b[:8,idx])
        self.assertGreater(np.abs(a[8,idx]-b[8,idx]).max(),0)

    def test_dropout(self):
        tasks = self.random()
        tasks[1][1] = np.empty((0,12)),np.array([])
        report,raw,_ = play(tasks,8)
        self.assertEqual(report["missing"],1)
        self.assertEqual(report["active"][1],19)
        self.assertTrue(np.isnan(raw[1,1]).all())

    def test_equal(self):
        a = self.random()
        for batch in a:
            batch[:] = [batch[0]]*8
        info,values,_ = play(a,1)
        np.testing.assert_allclose(info["final"],np.full((8,8),1/8))
        np.testing.assert_allclose(values[:,:,3],values[:,:,1])
        self.assertEqual(sparse(soft(np.zeros((1,8)))[0],7)[2],(0,7))

    def test_report(self):
        data = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(data["label_count"],15855)
        w = data["conditions"]["8"]
        self.assertFalse(w["passes"])
        self.assertTrue(w["sources"]["o4"]["passes"])
        self.assertEqual(w["traces"]["point_to_point_bytes"],14*8*7*12*8)
        self.assertAlmostEqual(sum(w["traces"][k] for k in ("own","same_type_other","other_type")),1.)
