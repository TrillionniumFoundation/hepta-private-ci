import unittest
import numpy as np

if __package__:
    from .history import expand, Stream
else:
    from history import expand, Stream


class Data:
    def __init__(self):
        self.x = np.random.default_rng(17).integers(0,2,(56,65), dtype=np.uint8)
        self.x[:, -1] = 1

    def blocks(self):
        return [slice(0,39), slice(39,40), slice(40,56)]


class Memory(unittest.TestCase):
    def test_local(self):
        raw = Data()
        agent = Stream()
        z = []
        for sl in raw.blocks():
            agent.reset()
            z.extend(agent.before(r) for r in raw.x[sl])
        full = expand(raw,"both")
        np.testing.assert_array_equal(z,full)
        self.assertEqual(full.shape,(56,163))
        self.assertTrue(full[32:39,-1].all())
        self.assertFalse(full[[0,39,40],65:130].any())
        self.assertTrue(full[[0,39,40],130].all())
        np.testing.assert_array_equal(expand(raw,"previous"), full[:,:130])
        np.testing.assert_array_equal(expand(raw,"clock"), np.c_[full[:,:65],full[:,130:]])
        np.testing.assert_array_equal(expand(raw,"none"), raw.x)

    def test_future_does_not_leak(self):
        x = Data()
        a = expand(x,"both")
        x.x[18:,:64] ^= 1
        b = expand(x,"both")
        np.testing.assert_array_equal(a[:18], b[:18])
        np.testing.assert_array_equal(a[18,65:], b[18,65:])

    def test_reset_and_copy(self):
        agent = Stream()
        x = np.ones(65, dtype=np.uint8)
        agent.before(x)
        x[4] = 0
        self.assertEqual(agent.before(x)[69], 1)
        agent.reset()
        self.assertEqual(agent.before(x)[69], 0)


if __name__ == "__main__":
    unittest.main()
