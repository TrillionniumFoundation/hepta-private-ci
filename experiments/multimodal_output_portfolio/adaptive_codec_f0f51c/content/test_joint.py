import unittest

import numpy as np
import torch
from joint import FEES, Joint, T, alternatives, continuous, expected_score, paths
from media import bands
from panel import design, paired, render, training_terms, visible


def synthetic():
    g = np.random.default_rng(590)
    return {
        "wav": g.integers(-300, 300, (5, 28, 800), dtype=np.int16),
        "frames": g.integers(20, 200, (5, 28, 32, 32, 3), dtype=np.uint8),
        "script": np.arange(5) % 2,
    }


class JointChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_reveal(self):
        table = synthetic()
        x = paired(design(table), table["script"])
        table["script"] = 1 - table["script"]
        table["frames"][:, 20:] = 0
        table["wav"][:, 20:] = 0
        y = paired(design(table), table["script"])
        np.testing.assert_array_equal(x[:5], y[:5])
        np.testing.assert_array_equal(x[:, :, 0:256], y[:, :, 0:256])
        table["frames"][:, 16:20] = 1
        table["wav"][:, 16:20] = 3
        np.testing.assert_array_equal(design(table)[:, 0], x[:5, 0, :256])

    def test_legal_observations(self):
        x = torch.randn(4, 3, 257, dtype=T)
        for name in ("qvi", "direct", "open"):
            model = Joint(name, 71)
            with torch.no_grad():
                r, c, out = model(x)
                y = x.clone()
                y[:, 1] *= -2
                a, b, p = model(y)
                torch.testing.assert_close(a, r, rtol=0, atol=0)
                torch.testing.assert_close(b[:, 1], c[:, 1], rtol=0, atol=0)
                for old, new in zip(out, p, strict=True):
                    torch.testing.assert_close(
                        old[:, [0, 2]], new[:, [0, 2]], rtol=0, atol=0
                    )
                if name == "open":
                    torch.testing.assert_close(c, b, rtol=0, atol=0)
                torch.testing.assert_close(
                    paths(r, c).exp().sum(1), torch.ones(4, dtype=T)
                )

    def test_allocation(self):
        q = torch.arange(12, dtype=T).reshape(1, 3, 4)
        expanded = alternatives(q)
        for i in range(11):
            out = q[0, 0].clone()
            if i:
                which, head = divmod(i - 1, 5)
                if head:
                    out[head - 1] = q[0, which + 1, head - 1]
                self.assertEqual(FEES[i], (which + 1) / 64 + int(head > 0) / 128)
            torch.testing.assert_close(out, expanded[0, i])

    def test_text_marginalization_and_derivative(self):
        r = torch.randn((4, 3), dtype=T)
        c = torch.randn((4, 2, 5), dtype=T)
        q = torch.rand((4, 3, 4), dtype=T, requires_grad=True)
        score = expected_score(r, c, q)
        v = alternatives(q)
        total = 0
        for sentence in (0, 1):
            prob = v[:, :, 0] if sentence else 1 - v[:, :, 0]
            outcome = torch.cat(
                (torch.full_like(v[:, :, :1], sentence), v[:, :, 1:]), 2
            )
            g = outcome.sum(2) / 8 + outcome.amin(2) / 2 - r.new_tensor(FEES)
            total = total + (torch.exp(-4 * g) * prob * paths(r, c).exp()).sum() / len(
                q
            )
        torch.testing.assert_close(score, -total.log() / 4)
        grad = torch.autograd.grad(score, q)[0]
        d = torch.randn_like(q)
        fd = (
            expected_score(r, c, q.detach() + 1e-6 * d)
            - expected_score(r, c, q.detach() - 1e-6 * d)
        ) / 2e-6
        self.assertLess(abs(float(fd - (grad * d).sum())), 1e-8)

    def test_render_and_tile_mse(self):
        data = synthetic()
        terms = {
            k: torch.as_tensor(v, dtype=T) for k, v in training_terms(data).items()
        }
        terms["x"] = torch.zeros(5, 3, 257, dtype=T)
        delta = torch.rand(5, 3, 5, 8, 8, dtype=T) * 0.05
        pred = (torch.zeros(5, 3, dtype=T), torch.ones(5, 3, 4, 16, dtype=T), delta)
        q, _ = continuous(pred, terms)
        frame = data["frames"][:, 15].astype(float) / 255
        target = data["frames"][:, 24].astype(float) / 255
        pixels = delta[:, 0, 0].numpy().repeat(4, 1).repeat(4, 2)
        direct = ((frame - target + pixels[:, :, :, None]) ** 2).mean((1, 2, 3))
        np.testing.assert_allclose(q[:, 0, 1], 1 / (1 + direct / 0.0025), atol=1e-14)
        view = visible(data, 0)
        _, spec = bands(view.audio[:, -4:])
        packet = render(view, 0, np.zeros(5), np.zeros(5), spec, np.zeros((5, 5, 8, 8)))
        np.testing.assert_array_equal(packet.audio, view.audio[:, -4:])
        np.testing.assert_array_equal(packet.image, view.visual[:, -1])


if __name__ == "__main__":
    unittest.main()
