import copy
import unittest

import numpy as np
import torch
from generator import Generator, ancestors
from losses import continuous
from policy_tree import FROM, MENU
from test_generator import fixture
from train_nine import optimizer

from retained import backward, explicit_zeros, retained, support


def weights(n):
    rng = np.random.default_rng(87061)
    for j in (0, 5, 69, 20, None, None):
        w = np.zeros((n, len(MENU)))
        if j is not None:
            w[:, j] = 1 / n
        else:
            r = rng.integers(0, n, 4 * n)
            c = rng.integers(0, len(MENU), 4 * n)
            w[r, c] = rng.uniform(-1, 1, len(r)) / n
            w[:, 0] = 1 / n
        yield w


class TestRetained(unittest.TestCase):
    def test_partition(self):
        for w in weights(100):
            keep = ancestors(w)
            query = np.ones_like(w)
            a, b = support(query, keep)
            np.testing.assert_array_equal(a + b, query)
            self.assertFalse(np.any(a * b))
            np.testing.assert_array_equal(a, keep[:, FROM].all(2))
            self.assertFalse((b * w).any())

    def test_rejection(self):
        _, batch, _ = fixture()
        model = Generator("hepta", 4)
        keep = np.zeros((len(batch["x"]), 5), dtype=bool)
        with self.assertRaises(ValueError):
            retained(model, batch, keep)
        keep[:, 0] = True
        keep[0, 3] = True
        with self.assertRaises(ValueError):
            retained(model, batch, keep)
        keep[0, 1] = True
        with torch.no_grad(), self.assertRaises(ValueError):
            retained(model, batch, keep)

    def test_full_trajectory(self):
        torch.set_num_threads(1)
        _, batch, _ = fixture(16)
        n = len(batch["x"])
        for kind in ("direct", "hepta"):
            ref = Generator(kind, 131)
            actual = copy.deepcopy(ref)
            a, b = (optimizer(net, 0.0003) for net in (ref, actual))
            keep = np.ones((n, 5), dtype=bool)
            missed = 0
            for w in weights(n):
                a.zero_grad(set_to_none=True)
                b.zero_grad(set_to_none=True)
                u, _ = continuous(ref, batch)
                u.backward(-u.new_tensor(w))
                explicit_zeros(ref)
                v = retained(actual, batch, keep)
                torch.testing.assert_close(v, u, atol=2e-14, rtol=1e-13)
                info = backward(actual, batch, keep, v, w)
                missed += info["missed_rows"]
                for x, y in zip(ref.parameters(), actual.parameters(), strict=True):
                    torch.testing.assert_close(y.grad, x.grad, atol=2e-13, rtol=1e-9)
                a.step()
                b.step()
                for x, y in zip(ref.parameters(), actual.parameters(), strict=True):
                    torch.testing.assert_close(y, x, atol=3e-11, rtol=1e-9)
                    for k in a.state[x]:
                        torch.testing.assert_close(
                            b.state[y][k], a.state[x][k], atol=1e-13, rtol=1e-9
                        )
                keep = ancestors(w)
            self.assertGreater(missed, n)


if __name__ == "__main__":
    unittest.main()
