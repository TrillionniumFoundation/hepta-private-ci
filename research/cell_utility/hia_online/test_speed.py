import json
import unittest

import numpy as np

from .speed import KIND,HERE,bits,dense,study,moments


class Speed(unittest.TestCase):
    def test_binary_packing(self):
        rng = np.random.default_rng(613)
        for n in (1,3,7,8,9,512,513):
            x = rng.integers(0,2,size=(n,65))
            y = np.eye(2,dtype=int)[rng.integers(0,2,n)]
            u = moments(x,y)
            np.testing.assert_array_equal(dense(x,y),u)
            np.testing.assert_array_equal(bits(x,y),u)

    def test_boundary_batch(self):
        rng = np.random.default_rng(8271)
        x = rng.integers(0,2,size=(130,65))
        y = np.eye(2,dtype=int)[rng.integers(0,2,130)]
        panels,weights = study(x,y,[1,66,130],repeats=2)
        for key in KIND:
            np.testing.assert_array_equal(weights[key],weights["integer"])
            self.assertLess(panels[key]["error"],1e-8)

    def test_record(self):
        v = json.loads((HERE/"speed_results.json").read_bytes())
        self.assertEqual(len(v["ends"]),16)
        self.assertEqual(v["ends"][-1],7725)
        for phase in ("cold","stream"):
            self.assertEqual(set(KIND),set(v[phase]))
            for k,s in v[phase].items():
                self.assertLess(s["peak_relative"],1e-10)
                self.assertEqual((s["unmatched"],s["cap"]),(0,0))
                for teacher in v["panels"].values():
                    self.assertEqual(teacher[phase][k]["flips"],0)
