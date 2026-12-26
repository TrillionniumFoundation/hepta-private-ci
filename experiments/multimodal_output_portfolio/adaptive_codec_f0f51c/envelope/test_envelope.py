import unittest

import numpy as np
import panel
import torch
from curves import FEE, GRID
from encoder import ALL, FINISH, Code
from joint import Joint, T

import content_value as cv
import recursion as rr


def fixture():
    rng = np.random.default_rng(16000)
    n = 6
    raw = {
        "frames": rng.integers(0, 256, (n, 25, 32, 32, 3), dtype=np.uint8),
        "wav": rng.integers(-800, 800, (n, 25, 800), dtype=np.int16),
        "script": rng.integers(0, 2, n),
        "actor": np.array([1, 1, 2, 3, 4, 5]),
    }
    prec = panel.preprocessing(raw)
    x = panel.paired(panel.normalize(panel.design(raw), **prec), raw["script"])
    batch = {
        k: torch.tensor(np.concatenate([a, a]), dtype=T)
        for k, a in panel.training_terms(raw).items()
    }
    batch["x"] = torch.tensor(x, dtype=T)
    return raw, cv.attach(batch, raw)


class Envelope(unittest.TestCase):
    def test_causal(self):
        raw, _ = fixture()
        f = raw["frames"]
        old = rr.initial(f[:, :16])
        f[:, 16:20] = 0
        np.testing.assert_array_equal(rr.initial(f[:, :16]), old)
        cut = rr.fit_cuts(raw)
        a = rr.record(raw, cut)
        f[:, 20:] = 0
        raw["script"][:] = 0
        raw["wav"][:] = 0
        b = rr.record(raw, cut)
        np.testing.assert_array_equal(a.z, b.z)
        np.testing.assert_array_equal(a.b, b.b)
        with self.assertRaises(ValueError):
            rr.initial(f[:, :17])

    def test_quadratic(self):
        raw, batch = fixture()
        model = Joint("supervised", 17)
        pred = cv.generate(model, batch["x"])
        _, _, ref = model(batch["x"])
        for x, y in zip(
            pred, (ref[0][:, 0], ref[1][:, 0], ref[2][:, 0], ref[2][:, 2]), strict=True
        ):
            torch.testing.assert_close(x, y, atol=1e-14, rtol=0)
        f = torch.tensor(np.tile(raw["frames"], (2, 1, 1, 1, 1)), dtype=T) / 255
        left, right = pred[2:]

        def endpoint(frame, delta):
            return frame[:, None] + delta.repeat_interleave(4, 2).repeat_interleave(
                4, 3
            ).unsqueeze(-1)

        x = endpoint(f[:, 15], left)
        y = endpoint(f[:, 19], right)
        target = f[:, [24, 20, 21, 22, 23]]
        full = torch.stack(
            [
                ((1 - i / 8) * x + i / 8 * y - target).square().mean((2, 3, 4))
                for i in range(9)
            ],
            2,
        )
        est = cv.visual(left, right, batch)
        torch.testing.assert_close(est, full, atol=1e-15, rtol=0)
        a = torch.autograd.grad(est.square().sum(), (left, right), retain_graph=True)
        b = torch.autograd.grad(full.square().sum(), (left, right), retain_graph=True)
        torch.testing.assert_close(a, b, atol=1e-14, rtol=0)
        audio = 1 / (1 + (pred[1] - batch["target_spectral"]).square().mean((1, 2)))
        z = (pred[0] * (2 * batch["label"] - 1)).sigmoid()
        z[6:] = 1.0
        manual = []
        for (i, v), price in zip(
            np.vstack(([0, 0], GRID)), np.r_[0.0, FEE], strict=True
        ):
            e = 0
            for text, prob in [(1, z), (0, 1 - z)]:
                q = torch.stack(
                    (
                        torch.full_like(z, text),
                        1 / (1 + full[:, 0, i] / 0.0025),
                        audio,
                        1 / (1 + full[:, 1:, v].mean(1) / 0.0025),
                    ),
                    1,
                )
                reward = q.sum(1) / 8 + q.amin(1) / 2 - price
                e = e + prob * (1 - torch.exp(-4 * reward)) / 4
            manual.append(e)
        u, _ = cv.values(pred, batch)
        torch.testing.assert_close(u, torch.stack(manual, 1), atol=1e-15, rtol=0)

    def test_grad(self):
        rng = np.random.default_rng(8)
        h = rr.History(np.arange(88) % 15, np.arange(88) % 4, rng.integers(0, 8, 88))
        hist_u = rng.uniform(-0.02, 0.245, (88, 82))
        for chi in (0.0, 1.0):
            for price in (0.0, rr.PRICE):
                plan = rr.policy(h, hist_u, chi, price=price)
                self.assertGreater(max(c.width for c in plan), 0)
                v, adj = rr.branch(h, hist_u, plan, chi, price)
                u = torch.tensor(hist_u, requires_grad=True)
                oracle = rr.direct(h, u, plan, chi, price)
                self.assertAlmostEqual(v, oracle.item(), 14)
                np.testing.assert_allclose(
                    adj, torch.autograd.grad(oracle, u)[0], atol=2e-17, rtol=1e-14
                )
                d = rng.normal(size=hist_u.shape)
                pm = []
                for step in [-1e-7, 1e-7]:
                    new = hist_u + step * d
                    act = rr.policy(h, new, chi, price=price)
                    self.assertEqual(act, plan)
                    pm.append(rr.branch(h, new, act, chi, price)[0])
                self.assertAlmostEqual((pm[1] - pm[0]) / 2e-7, (adj * d).sum(), 8)

    def test_tie_and_crossing(self):
        h = rr.History(np.arange(32), np.arange(32) // 8, np.arange(32) % 8)
        u = np.full((32, 82), 0.1)
        stop = (FINISH,) * 4
        buy = (Code(0, (ALL,), (1,)),) * 4
        self.assertEqual(rr.policy(h, u), stop)
        u1 = u.copy()
        u1[:, 1] += 1e-6
        self.assertEqual(rr.policy(h, u1), buy)
        initial, w = rr.branch(h, u, stop)
        self.assertEqual(w[:, 1].sum(), 0)
        v, w = rr.branch(h, u, buy)
        self.assertEqual(initial, v)
        self.assertAlmostEqual(w[:, 1].sum(), 0.8)
        self.assertAlmostEqual(
            (rr.branch(h, u1, buy)[0] - initial) / 1e-6, 0.8 - 1e-6, 9
        )
        self.assertGreater(rr.branch(h, u1, buy)[0] - initial, rr.GAP)

    def test_network(self):
        raw, batch = fixture()
        h = rr.record(raw, rr.fit_cuts(raw))
        model = Joint("supervised", 17)
        plan = (
            FINISH,
            Code(0, (ALL,), (81,)),
            Code(1, (85, 170), (4, 56)),
            Code(0, (ALL,), (12,)),
        )

        def forward():
            return cv.values(cv.generate(model, batch["x"]), batch)[0]

        u = forward()
        _, w = rr.branch(h, u.detach().numpy(), plan)
        val = rr.direct(h, u, plan)
        pars = tuple(model.parameters())
        g = torch.autograd.grad(val, pars, retain_graph=True, allow_unused=True)
        u.backward(torch.from_numpy(w))
        for x, y in zip(pars, g, strict=True):
            torch.testing.assert_close(x.grad, y, rtol=1e-11, atol=1e-14)
        trial = (
            model.text.weight,
            model.acoustic.weight,
            model.visual.weight,
            model.physical.p,
            model.physical.adapter,
            model.drive.weight,
            model.encoder[0].weight,
        )
        gen = torch.Generator().manual_seed(652)
        with torch.no_grad():
            for p in trial:
                self.assertGreater(p.grad.norm().item(), 1e-15)
                ref = p.clone()
                direction = torch.randn(p.shape, dtype=T, generator=gen)
                direction = direction / direction.norm()
                values = []
                for eps in (-1e-5, 1e-5):
                    p.copy_(ref + eps * direction)
                    values.append(rr.branch(h, forward().numpy(), plan)[0])
                p.copy_(ref)
                self.assertAlmostEqual(
                    (values[1] - values[0]) / 2e-5, (direction * p.grad).sum().item(), 9
                )
        self.assertIsNone(model.root.weight.grad)
        self.assertIsNone(model.child.weight.grad)


if __name__ == "__main__":
    unittest.main()
