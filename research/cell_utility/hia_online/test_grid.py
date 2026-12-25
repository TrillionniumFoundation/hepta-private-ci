import hashlib
from itertools import product
import json
import unittest

import numpy as np

from .grid import exhaustive,HERE
from .pairs import reference


class Optimal(unittest.TestCase):
    def test_common_small_systems(self):
        c = np.array(list(product(range(5),repeat=4))).reshape(-1,2,2).transpose(1,0,2)
        for r in (1,2,3,4,7,65535):
            best,stat = exhaustive(c,r)
            d = np.abs(best-reference(c,r))
            self.assertLessEqual(d.sum(axis=0).max(),1)
            self.assertEqual(d.sum(),stat["bias"]+stat["weight"])

    def test_record(self):
        data = json.loads((HERE/"grid_results.json").read_bytes())
        self.assertEqual(hashlib.sha256((HERE/"grid.hepta").read_bytes()).hexdigest(),data["source"])
        self.assertEqual((data["tests"],data["rejections"],data["coefficients"]),(207,14,71964))
        old = json.loads((HERE/"pair_results.json").read_bytes())
        for k,v in data["corrections"].items():
            self.assertEqual(v["bias"]+v["weight"],old["grid"][k]["improvable"])
            self.assertEqual(v["gain"],old["grid"][k]["loss_gap_units"])
        for teacher,rows in data["panels"].items():
            for k,v in rows.items():
                self.assertEqual(v["flips"],0)
                self.assertEqual(v["per_class"],old["panels"][teacher][k]["independent"]["per_class"])
