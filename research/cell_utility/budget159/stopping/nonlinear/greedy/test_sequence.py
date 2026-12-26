import unittest
import numpy as np

if __package__:
    from .sequence import stepwise
else:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sequence import stepwise


def loss(x, y, ridge):
    b = np.linalg.lstsq(np.vstack([x, np.sqrt(ridge)*np.eye(x.shape[1])]),
                        np.pad(y, ((0,x.shape[1]),(0,0))), rcond=None)[0]
    return np.sum((x@b-y)**2)+ridge*np.sum(b*b)


class ForwardTest(unittest.TestCase):
    def test_brute_force(self):
        rng = np.random.default_rng(8)
        for n in (7, 64, 257):
            x = rng.integers(0, 2, (n, 5)).astype(float)
            x[:, 4] = 1
            y = np.eye(3)[rng.integers(0, 3, n)]
            z = rng.integers(0, 2, (n, 13)).astype(float)
            z[:, -1], z[:, -2] = z[:, 0], 0.
            for p in (.5, 4):
                v = x
                todo = set(range(z.shape[1]))
                for k, drop in stepwise(x, y, z, p, 11):
                    a = loss(v, y, p)
                    brute = {i: a-loss(np.c_[v, z[:, i]], y, p) for i in todo}
                    self.assertAlmostEqual(drop, max(brute.values()), places=10)
                    self.assertAlmostEqual(drop, brute[k], places=10)
                    v = np.c_[v, z[:, k]]
                    todo.remove(k)

    def test_empty_and_zero(self):
        x = np.eye(4)
        self.assertEqual(stepwise(x, x, x[:, :0], 1, 2), [])
        self.assertEqual(stepwise(x, x, np.zeros((4, 3)), 1, 4), [(i, 0.) for i in range(3)])
        with self.assertRaises(ValueError):
            stepwise(x, x, x, 1, 4, 3)

    def test_truncation(self):
        rng = np.random.default_rng(902)
        x = rng.normal(size=(81, 5))
        y = rng.normal(size=(81, 4))
        z = rng.integers(0, 2, size=(81, 28)).astype(float)
        keep = sorted(range(28), key=lambda i: loss(np.c_[x, z[:, i]], y, 4))[:9]
        keep.sort()
        ref = stepwise(x, y, z[:, keep], 4, 8)
        self.assertEqual([keep[i] for i, _ in ref], [k for k, _ in stepwise(x, y, z, 4, 8, 9)])


if __name__ == "__main__":
    unittest.main()
