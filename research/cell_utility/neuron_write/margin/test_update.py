import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional Torch")
class Bound(unittest.TestCase):
    def test_inequality(self):
        import torch
        from .update import advance, center
        rng = torch.Generator().manual_seed(2200)
        count = 0
        for d in (3, 11, 128):
            for _ in range(100):
                z, a = center(torch.randn((2,d), generator=rng, dtype=torch.double))
                bias, k = torch.randn(2, generator=rng, dtype=torch.double)
                k = k.abs()+.25
                step = advance(z, a, bias, k, 1e-5)
                if step is None:
                    continue
                new = z+k*step
                self.assertGreaterEqual(float(a@new/(new.square().mean()+1e-5).sqrt()+bias),
                                        1.-1e-10)
                count += 1
        self.assertGreater(count, 90)

    def test_degenerate(self):
        import torch
        from .update import advance
        z = torch.tensor([-1., 1.])
        self.assertIsNone(advance(z, z*0, 0., 1., 1e-5))
        self.assertIsNone(advance(z, -z, 0., 0., 1e-5))
        self.assertIsNone(advance(z, z, 3., 1., 1e-5))
