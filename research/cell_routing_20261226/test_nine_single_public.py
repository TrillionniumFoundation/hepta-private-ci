from copy import deepcopy
from fractions import Fraction as Q
from math import exp
import json
import unittest

import nine_single_public as pub
from nine_iut import Panel


class Public(unittest.TestCase):
    def test_all(self):
        record = pub.audit()
        data = pub.ROOT/"nine_single_bounds.json"
        self.assertEqual(data.read_bytes(),pub.dump(record))
        self.assertEqual(record["coordinates"],13824)
        self.assertLessEqual(record["combined_upper_ceil"],8230000000)

    def test_pad_and_two_distributions(self):
        for group in pub.H:
            p = Panel((group,"independent"))
            bounds = [p.bound(k) for k in range(-800,max(p.limits)+1)]
            self.assertEqual(pub.risk_range(p.limits,p.eta),(min(bounds),max(bounds)))

    def test_exact_budget(self):
        for k in [5,7,17]:
            self.assertTrue(pub.exp_upper(k)>0)
            self.assertAlmostEqual(float(pub.exp_upper(k)),exp(-k),places=16)
        self.assertLess(pub.exp_upper(17)*13824,Q(573,10**6))

    def test_moment_or_linear_cap_mismatch(self):
        r = json.loads((pub.ROOT/"nine_single_result.json").read_bytes())["comparison"]["rows"][0]
        for field in ("moment_sums","linear_bounds","log_lower_floor"):
            altered = deepcopy(r)
            if field=="moment_sums":
                altered[field][1][3] = "-1"
            elif field=="linear_bounds":
                altered[field][0] = "1"
            else:
                altered[field][0] += 1
            with self.assertRaises(ValueError):
                pub.estimates(altered)
