import copy
import unittest

import numpy as np
import torch
from adjoint import fit_rule
from generator import Generator
from test_generator import fixture

import readout as rd


class Layers(unittest.TestCase):
    def test_updates(self):
        torch.set_num_threads(1)
        _, batch, law = fixture(24)
        model = Generator("hepta", 17)
        cached = rd.cache(model, batch)
        self.assertFalse(cached["x"].requires_grad)
        for arm in ("E", "S"):
            a = copy.deepcopy(model)
            b = copy.deepcopy(model)
            u = rd.restricted(a)
            rd.restricted(b)
            aup = rd.learn(u, cached, law, arm, steps=3)
            bup = rd.learn(b, batch, law, arm, steps=3)
            for p, q in zip(aup["steps"], bup["steps"], strict=True):
                self.assertEqual(p["plan"], q["plan"])
                for k in ("objective", "supervised"):
                    self.assertAlmostEqual(p[k], q[k], places=13)
            self.assertEqual(rd.check(model, a), rd.check(model, b))
            for p, q in zip(a.parameters(), b.parameters(), strict=True):
                torch.testing.assert_close(p, q, atol=1e-13, rtol=1e-12)
            np.testing.assert_allclose(
                fit_rule(u, cached, law, arm)[2],
                fit_rule(a, batch, law, arm)[2],
                rtol=1e-13,
                atol=1.0e-14,
            )

    def test_scope(self):
        base = Generator("hepta", 17)
        for k in (
            "encoder.0.weight",
            "drive.weight",
            "physical.p",
            "physical.adapter",
            "join.0.bias",
            "physical.waiting",
        ):
            p = copy.deepcopy(base)
            with torch.no_grad():
                p.text.bias[0] += 1
                p.state_dict()[k].view(-1)[0] += 1
            with self.assertRaises(ValueError):
                rd.check(base, p)


if __name__ == "__main__":
    unittest.main()
