import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional CPU Torch environment")
class SingleSlot(unittest.TestCase):
    def test_minimum_norm(self):
        import torch
        from .solve import row_update
        x = torch.eye(128)[:5]
        row, rank = row_update(x, torch.zeros(257), torch.ones(5))
        self.assertEqual(rank, 5)
        self.assertTrue(torch.allclose(row[:5], torch.full((5,), 1/6)))
        self.assertAlmostEqual(float(row[-1]), 5/6)
        self.assertEqual(int(row[5:-1].count_nonzero()), 0)

    def test_common_shift(self):
        import torch
        from .solve import center
        r = torch.arange(210).view(7, 30).double()
        self.assertTrue(torch.equal(center(r), center(r+r[:, :1])))

    def test_margin(self):
        import torch
        from .solve import margins
        z = torch.tensor([[1., 0., -1.], [-3., 4., 1.]])
        self.assertEqual(margins(z, 1).tolist(), [-1., 3.])
