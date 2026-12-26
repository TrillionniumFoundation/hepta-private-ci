import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from curves import mix
from visual import blended_visual

from emit import HERE, SPECS, render, selected
from online import Control, Pixels, data


class FormationMachine(unittest.TestCase):
    def test_exact_sources(self):
        for corpus, mode in SPECS:
            f = HERE / f"{corpus}_{mode}.hia"
            self.assertEqual(render(selected(corpus, mode)), f.read_bytes())

    def test_reject_wrong_origin(self):
        rule = SimpleNamespace(coefficients=lambda: (7, 3))
        with self.assertRaises(ValueError):
            blended_visual(rule, None, None, None, (0, 2, 0, 0), None)

    def test_disallow_early_and_repeated(self):
        c = Control(None)
        with self.assertRaises(ValueError):
            c.needs_message()
        with self.assertRaises(ValueError):
            c.coefficients()
        with self.assertRaises(ValueError):
            c.observe({}, {}, 0, {})
        with self.assertRaises(ValueError):
            c(5, {}, ())
        with self.assertRaises(ValueError):
            c.decode(1)

    def test_mix_validation(self):
        x = np.zeros((1, 32, 32, 3), dtype="u1")
        movie = np.zeros((1, 4, 32, 32, 3), dtype="u1")
        current = SimpleNamespace(
            image=x + 100,
            video=movie,
            script=np.zeros(1, dtype="u1"),
            audio=None,
            design=None,
            prob=None,
        )
        base = SimpleNamespace(image=x, video=movie)
        with patch("visual.from_words", return_value=base):
            rule = SimpleNamespace(coefficients=lambda: (4, 0), pixels=mix)
            z = blended_visual(rule, {0: None}, {0: None}, 0, (0, 2, 0, 0), current)
            np.testing.assert_array_equal(z.image, x + 50)
            rule.pixels = lambda p, q, k: q
            with self.assertRaises(AssertionError):
                blended_visual(rule, {0: None}, {0: None}, 0, (0, 2, 0, 0), current)

    @unittest.skipUnless(
        os.environ.get("FORMATION_BUILD"), "requires a qualified HIA build"
    )
    def test_compiled_images(self):
        directory = Path(os.environ["FORMATION_BUILD"])
        kernel = Pixels(directory, data(HERE / "build_v1.json")["pixels"])
        rng = np.random.default_rng(682)
        for shape in ((1, 32, 32, 3), (1, 4, 32, 32, 3)):
            x, y = rng.integers(0, 256, size=(2, *shape), dtype="u1")
            for k in range(9):
                np.testing.assert_array_equal(kernel(x, y, k), mix(x, y, k))
            for k in (True, 9, -1):
                with self.assertRaises(ValueError):
                    kernel(x, y, k)
            with self.assertRaises(ValueError):
                kernel(x[..., ::-1], y, 1)


if __name__ == "__main__":
    unittest.main()
