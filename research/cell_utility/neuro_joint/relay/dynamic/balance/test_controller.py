from types import SimpleNamespace
from unittest import TestCase

import numpy as np

from ..model import features,gate_values,votes
from .controller import center,relocate,scalar_sum,supervised


class TestController(TestCase):
    def test_half_split(self):
        rng = np.random.default_rng(73)
        x = rng.normal(size=(101,320)).astype(np.float32)
        data = SimpleNamespace(x=x,ids=np.arange(101),half=np.r_[np.zeros(100),1.])
        before = votes(12)
        shift = relocate(before)
        np.testing.assert_array_equal(np.roll(shift["routing"],-1,axis=0),before["routing"])
        for g in (before,shift):
            result,receipt = center(data,np.arange(100),g)
            self.assertEqual(receipt["scan_bytes"],3200)
            p = gate_values(features(x[:100]),result,True)[0]
            self.assertEqual(int((p>=.5).sum()),50)
            self.assertEqual(sum(v.size for v in result.values()),321)
        for fn in (center,supervised):
            with self.assertRaises(ValueError):
                fn(data,np.array([100]),before if fn is center else 11)

    def test_ties_are_preserved(self):
        data = SimpleNamespace(x=np.zeros((17,320),dtype=np.float32),ids=np.arange(17),
                               half=np.zeros(17))
        g,receipt = center(data,data.ids,votes(4))
        self.assertEqual(receipt["ties"],17)
        self.assertTrue(np.all(gate_values(features(data.x),g,True)==.5))
        with self.assertRaises(ValueError):
            scalar_sum(bytes(31),1)
