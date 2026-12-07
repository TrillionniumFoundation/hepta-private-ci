"""Independent decimal rate identity and complete-arm feedback bounds."""
from decimal import Decimal, localcontext
import json
from pathlib import Path
import unittest

import numpy as np

from positive_paired import bernoulli_pair, paired_rate_function
from positive_taylor import admission
from operators import ARMS
from probe_mesh import promoted_model


class PairedRateTests(unittest.TestCase):
    def test_signed_bernoulli_pair_against_decimal(self):
        values = np.array([-100., -61., -60., -1., -.001, -.0009, -1e-10,
                           -0., 0., 1e-10, .0009, .001, 1., 60., 61., 100.])
        up, down = bernoulli_pair(values)
        with localcontext() as context:
            context.prec = 80
            for sign, actual in ((-1, up), (1, down)):
                reference = []
                for value in values:
                    z = Decimal.from_float(float(sign*value))
                    reference.append(float(z/(z.exp()-1)) if z else 1.)
                np.testing.assert_allclose(actual, reference, rtol=4e-15, atol=0)
                self.assertGreaterEqual(float(actual.min()), 0.)

    def test_all_arm_rates_match_and_remain_admitted(self):
        root = Path(__file__).resolve().parent.parent
        tables = np.load(root / "frozen_tables.npz", allow_pickle=False)
        manifest = json.loads((root / "TABLES.json").read_text())
        drives = np.linspace(-30, 30, 4097)[None, :]
        for arm in ARMS[:-1]:
            for dt in (.025, .0125, .00625, .003125):
                model = promoted_model(arm, dt, tables, manifest)
                up, down = paired_rate_function(model)(drives)
                old_up, old_down = model.rates(drives)
                np.testing.assert_allclose(up, old_up, rtol=4e-15, atol=0)
                np.testing.assert_allclose(down, old_down, rtol=4e-15, atol=0)
                self.assertGreaterEqual(float(min(up.min(), down.min())), 0.)
                self.assertLessEqual(float((up+down).max()), admission(model)["exit_rate_bound"])


if __name__ == "__main__":
    unittest.main()
