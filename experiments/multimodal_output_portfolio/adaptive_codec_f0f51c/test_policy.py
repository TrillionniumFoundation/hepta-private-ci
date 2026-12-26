import itertools
import math
import unittest

import torch

from policy import PATHS, Portfolio, pooled
from qvi_torch import validate


class ControlTests(unittest.TestCase):
    def setUp(self):
        g = torch.Generator().manual_seed(8013)
        self.x = torch.randn((4, 4, 768), dtype=torch.float64, generator=g) / math.sqrt(
            768
        )
        self.events = torch.randn((4, 4, 16), dtype=torch.float64, generator=g)
        self.reward = torch.rand((4, 17), dtype=torch.float64, generator=g)
        self.model = Portfolio("qvi", 17)

    def test_pathwise(self):
        self.assertEqual(
            PATHS,
            tuple(p for k in (0, 1, 2) for p in itertools.permutations(range(4), k)),
        )
        for variant in ("open", "direct", "qvi"):
            m = Portfolio(variant, 17)
            law = m(self.x, self.events).exp()
            self.assertTrue(torch.allclose(law.sum(1), torch.ones_like(law[:, 0])))
            for i, x in enumerate(self.x):
                r, state, d = m.begin(x[None])
                base = r.softmax(1)[0]
                children = []
                for a in range(4):
                    row = m.resume(
                        state, d, torch.tensor([a]), self.events[i : i + 1, a]
                    ).softmax(1)[0]
                    self.assertEqual(float(row[a].detach()), 0)
                    children.append(row)
                independent = torch.stack(
                    [
                        base[4]
                        if not path
                        else base[path[0]]
                        * children[path[0]][path[1] if len(path) > 1 else 4]
                        for path in PATHS
                    ]
                )
                torch.testing.assert_close(law[i], independent, rtol=1e-12, atol=1e-13)

    def test_feedback_causality(self):
        for variant in ("open", "qvi", "direct"):
            m = Portfolio(variant, 3)
            original = m(self.x, self.events)
            alt = self.events.clone()
            alt[:, 1] += 1.0
            changed = m(self.x, alt)
            for j, p in enumerate(PATHS):
                if not p or p[0] != 1 or variant == "open":
                    torch.testing.assert_close(
                        original[:, j], changed[:, j], rtol=0, atol=0
                    )
            if variant != "open":
                self.assertGreater((changed - original).abs().max().item(), 1e-6)

    def test_full_gradient(self):
        m = self.model
        value = pooled(m(self.x, self.events), self.reward, 4.0)
        value.backward()
        for param in m.parameters():
            self.assertGreater(param.grad.norm().item(), 0.0)
            direction = torch.cos(
                torch.arange(param.numel(), dtype=param.dtype)
            ).view_as(param)
            direction /= direction.norm()
            predicted = (param.grad * direction).sum()
            with torch.no_grad():
                x = param.detach().clone()
                sides = []
                for sign in (1, -1):
                    param.copy_(x + sign * direction * 1e-5)
                    sides.append(pooled(m(self.x, self.events), self.reward, 4.0))
                param.copy_(x)
            torch.testing.assert_close(
                predicted, (sides[0] - sides[1]) / 2e-5, rtol=1.0e-5, atol=1.0e-9
            )

    def test_joint_law_and_root(self):
        lp = self.model(self.x, self.events)
        for eta in (0.0, 1e-9, 4.0):
            value = pooled(lp, self.reward, eta)
            p = lp.exp()
            expected = (
                (p * self.reward).sum() / 4
                if eta < 1.0e-8
                else -math.log((p * (-eta * self.reward).exp()).sum().item() / 4) / eta
            )
            self.assertAlmostEqual(
                value.item(),
                float(
                    expected.detach()
                    if isinstance(expected, torch.Tensor)
                    else expected
                ),
                places=8,
            )
        split = torch.stack(
            [
                pooled(row[None], reward[None], 4.0)
                for row, reward in zip(lp, self.reward, strict=True)
            ]
        )
        self.assertLess(
            float(pooled(lp, self.reward, 4.0).detach()), float(split.mean().detach())
        )

    def test_rejection(self):
        model = self.model
        for v in (-1, 4, 5):
            _, s, d = model.begin(self.x)
            with self.assertRaises(ValueError):
                model.resume(s, d, torch.full((4,), v), self.events[:, 0])
        lp = model(self.x, self.events)
        with self.assertRaises(ValueError):
            pooled(lp + 1, self.reward, 4.0)
        with self.assertRaises(ValueError):
            pooled(lp, self.reward, math.nan)
        _, s, _ = model.begin(self.x)
        with self.assertRaises(ValueError):
            validate((*s[:3], s[3] + 0.1))


if __name__ == "__main__":
    unittest.main()
