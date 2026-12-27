"""Checks against the released weights. Run with python test_run.py."""
import unittest
from unittest.mock import patch

import numpy as np

import run


class TestPrefill(unittest.TestCase):
    def test_attention_chunks(self):
        rng = np.random.default_rng(7)
        q, k, v = [rng.standard_normal(shape) for shape in ((7, 3), (10, 3), (10, 5))]
        for causal in (False, True):
            # Three cached keys, then seven new rows. Force a partial last chunk.
            ends = range(4, 11) if causal else [10] * len(q)
            expected = [run.softmax(row @ k[:end].T / np.sqrt(3)) @ v[:end] for row, end in zip(q, ends)]
            with patch.object(run, "MAX_SCORES", 30):
                np.testing.assert_allclose(run.attend(q, k, v, causal), expected, atol=1e-13)

    def test_parity(self):
        net = run.load("parity")
        io = net["cfg"]["io"]
        for bits in ("1", "0011101", "10" * 19):
            toks = run.prompt("parity", io, bits)
            with patch.object(run, "MAX_SCORES", 100):
                gen = run.generate(net, toks)
            self.assertEqual(run.answer("parity", io, gen), run.truth("parity", toks, io))

    def test_cached_decoding(self):
        for name, n in (("checker", 4), ("hanoi", 5)):
            net = run.load(name)
            io = net["cfg"]["io"]
            toks = run.prompt(name, io, str(n))
            with patch.object(run, "MAX_SCORES", 32):
                gen = run.generate(net, toks)
            valid, goal, moves, best = run.check(name, n, io, gen)
            self.assertTrue(valid and goal)
            self.assertEqual(moves, best)


if __name__ == "__main__":
    unittest.main()
