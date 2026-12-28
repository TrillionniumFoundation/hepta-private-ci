"""Independent no-data checks. Run python3 -B test_layer.py in this directory."""

import ctypes as ct
import unittest

from bench import Native, H, backward, flow, forward, np, parity


class LayerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Native()

    def test_short_and_long_sequences(self):
        rng = np.random.default_rng(194)
        for d, n, t in ((8, 3, 1), (16, 6, 66), (3, 1, 1024)):
            x = 8 * rng.standard_normal((n, t, d))
            p = flow.init("hx", d, H, 10, rng)
            dy = rng.standard_normal((n, 10))
            parity(self.engine, p, x, dy)
            if t < 100:
                _, tape, _ = forward(self.engine, p, x)
                grads = backward(self.engine, p, tape, dy, input_grad=True)
                for key, arr in dict(p, X=x).items():
                    unit = rng.standard_normal(arr.shape)
                    unit /= np.linalg.norm(unit)
                    orig = arr.copy()
                    prod = []
                    for h in (2e-6, -2e-6):
                        arr[:] = orig + h * unit
                        prod.append((forward(self.engine, p, x)[0] * dy).sum())
                    arr[:] = orig
                    finite = (prod[0] - prod[1]) / 4e-6
                    self.assertLess(abs(finite - (unit * grads[key]).sum()), 2e-7)

    def test_array_contract(self):
        for n, t, h in ((1, 2, 4), (0, 2, H), (1, 0, H)):
            with self.assertRaises(ValueError):
                self.engine.forward(np.zeros((n, t, h)), np.eye(h))
        for bad in (np.ones((2, 1, H), dtype="f"), np.ones((2, 2, H))[:, :, ::-1]):
            with self.assertRaises(ct.ArgumentError):
                self.engine.forward(bad, np.eye(H))


if __name__ == "__main__":
    unittest.main()
