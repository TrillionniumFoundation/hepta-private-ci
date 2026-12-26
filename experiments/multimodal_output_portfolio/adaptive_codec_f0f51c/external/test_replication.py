import itertools
import unittest
from fractions import Fraction

import backward
import learn
import numpy as np
import torch
from portfolio import Set

from evidence import assess, cluster, exact_changes, holm, sign_test
from segments import Unusable, audio_bins
from source import verify


class Replication(unittest.TestCase):
    def test_verify(self):
        with self.assertRaises(ValueError):
            verify(b"abcd", ("0" * 64, 4))
        with self.assertRaises(ValueError):
            verify(b"abcd", ("0" * 64, 3))

    def test_resample(self):
        for rate in (8000, 11025, 44100, 48000):
            signal = np.zeros((25 * rate + 9) // 10)
            first = (20 * rate + 9) // 10
            signal[first:] = 0.4
            wave = audio_bins(signal, rate)
            self.assertEqual(wave.shape, (25, 800))
            self.assertEqual(np.count_nonzero(wave[:20]), 0)
            self.assertGreater(wave[20:].min(), 0)
            with self.assertRaises(Unusable):
                audio_bins(signal[:-1], rate)

    def test_pair(self):
        # The old 720 recording permutation sequence stays identical.
        for seed in learn.SEEDS:
            g = torch.Generator().manual_seed(seed + 59200)
            legacy = torch.cat([torch.randperm(720, generator=g) for _ in range(13)])[
                : 192 * 48
            ]
            new = torch.stack(list(learn.schedule(seed)))
            self.assertTrue(torch.equal(new[:, :48].flatten(), legacy))
            n = 399
            k = torch.stack(list(learn.schedule(seed, n)))
            self.assertTrue(torch.equal(k[:, :48] + n, k[:, 48:]))
            self.assertTrue(
                torch.equal(k[:, :48].flatten()[:n].sort().values, torch.arange(n))
            )

    def test_split(self):
        groups = np.repeat(np.arange(1001, 1049), 3)
        splits = (groups - 1001) // 8
        splits[2] = 3
        data = Set(np.zeros((len(groups), 3, 2)), np.ones((len(groups), 114)), groups)
        with self.assertRaises(ValueError):
            backward.learn(data, fold=splits)

    def test_exact(self):
        g = np.random.default_rng(378)
        for n in range(1, 13):
            for d in (
                g.integers(-5, 6, n).tolist(),
                [0] * n,
                [1] * n,
                [0] * (n - 1) + [-1],
            ):
                brute = sum(
                    sum(a * b for a, b in zip(s, d, strict=True)) >= sum(d)
                    for s in itertools.product((-1, 1), repeat=n)
                )
                self.assertEqual(sign_test(d), (brute, 2**n))
        self.assertEqual(sign_test([0] * 28), (2**28, 2**28))
        self.assertEqual(sign_test([1] * 28), (1, 2**28))

    def test_equal_people(self):
        z = np.array([[1.0, 1.0], [0.5, 0.75], [0.5, 0.25], [0.5, 0.75]])
        actors = np.array([1, 2, 2, 2])
        self.assertEqual(cluster(z, actors)[:, 0].mean(), 0.75)
        d = exact_changes(z, actors, 0, 1)
        self.assertEqual(d, [0, 1])
        # Resolves a tiny nonzero difference even if the rounded means compare equal.
        z[3, 1] = np.nextafter(0.5, 0.0)
        self.assertEqual(cluster(z, actors)[1, 1], 0.5)
        self.assertLess(exact_changes(z, actors, 0, 1)[1], 0)
        self.assertEqual(holm([0.02, 0.01, 0.011]), [0.03, 0.03, 0.03])

    def test_complete(self):
        group = np.repeat(np.arange(14), np.arange(1, 15))
        base = np.tile([0.9, 0.5, 0.5, 0.6, 0.4], (len(group), 1))
        r = assess(base, group)
        self.assertTrue(r["feedback_both"])
        self.assertEqual(r["paired"][1]["holm"], float(Fraction(3, 2**14)))
        self.assertAlmostEqual(r["paired"][2]["low"], np.log(1.5) / 4)
        q = assess(base * 0 + 1, group)
        self.assertFalse(q["feedback_both"])
        self.assertEqual(q["paired"][0]["p"], 1)


if __name__ == "__main__":
    unittest.main()
