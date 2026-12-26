"""Local derivative checks for the sequence baselines, using only NumPy."""

import unittest

import numpy as np

from baselines import init, run


def _lif_tangent(params, delta, inputs):
    """Independent forward sensitivities for the stipulated spike surrogate."""
    state = np.zeros((inputs.shape[0], len(params["offset"])))
    previous = np.zeros_like(state)
    dstate = np.zeros_like(state)
    dprevious = np.zeros_like(state)
    ds = []
    spikes = []
    for x in inputs.swapaxes(0, 1):
        state = 0.75 * (state - previous) + (x @ params["input"] + params["offset"])
        state += previous @ params["rec"]
        dstate = 0.75 * (dstate - dprevious) + x @ delta["input"] + delta["offset"]
        dstate += previous @ delta["rec"] + dprevious @ params["rec"]
        previous = (state >= 1).astype(float)
        dprevious = dstate * np.clip(np.minimum(state, 2 - state), 0, 1)
        ds.append(dprevious)
        spikes.append(previous)
    features = np.concatenate((np.mean(spikes, axis=0), spikes[-1]), axis=1)
    df = np.concatenate((np.mean(ds, axis=0), ds[-1]), axis=1)
    return df @ params["out"] + features @ delta["out"] + delta["bias"]


class BaselineTest(unittest.TestCase):
    def test_smooth_coordinates(self):
        rng = np.random.default_rng(117)
        x = rng.standard_normal((3, 5, 3))
        dy = rng.standard_normal((3, 4))
        epsilon = 2e-6
        for name in ("tanh", "transformer", "wide"):
            params = init(name, 3, 8, 4, rng)
            _, _, grads, _ = run(name, params, x, dy)
            self.assertEqual(set(grads), set(params))
            for key, mat in params.items():
                with self.subTest(kind=name, tensor=key):
                    finite = np.empty_like(mat)
                    for idx in np.ndindex(mat.shape):
                        old = mat[idx]
                        mat[idx] = old + epsilon
                        plus = run(name, params, x)[0]
                        mat[idx] = old - epsilon
                        minus = run(name, params, x)[0]
                        mat[idx] = old
                        finite[idx] = ((plus - minus) * dy).sum() / (2 * epsilon)
                    np.testing.assert_allclose(grads[key], finite, rtol=2e-6, atol=2e-8)

    def test_lif_surrogate_adjoint(self):
        rng = np.random.default_rng(48)
        x = rng.standard_normal((7, 8, 8))
        params = init("lif", 8, 16, 10, rng)
        dy = rng.standard_normal((7, 10))
        _, _, grads, stats = run("lif", params, x, dy)
        self.assertTrue(0 < stats["spike_rate"] < 1)
        for _ in range(5):
            delta = {key: rng.standard_normal(mat.shape) for key, mat in params.items()}
            lhs = (_lif_tangent(params, delta, x) * dy).sum()
            rhs = sum((grads[key] * val).sum() for key, val in delta.items())
            np.testing.assert_allclose(lhs, rhs, rtol=1e-11, atol=1e-11)

    def test_batch_independence(self):
        rng = np.random.default_rng(19)
        x = rng.standard_normal((4, 6, 16))
        dy = rng.standard_normal((4, 10))
        for name in ("tanh", "lif", "transformer", "wide"):
            with self.subTest(kind=name):
                params = init(name, 16, 16, 10, rng)
                logits, features, grads, _ = run(name, params, x, dy)
                self.assertEqual(features.shape, (4, 32))
                singles = [run(name, params, x[i:i+1], dy[i:i+1]) for i in range(4)]
                for idx, value in enumerate((logits, features)):
                    np.testing.assert_allclose(
                        np.vstack([item[idx] for item in singles]), value, atol=1e-12
                    )
                for key in params:
                    np.testing.assert_allclose(
                        sum(item[2][key] for item in singles), grads[key], atol=1e-12
                    )


if __name__ == "__main__":
    unittest.main()
