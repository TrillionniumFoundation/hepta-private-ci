from unittest import TestCase
from . import mixtures as m


class Weights(TestCase):
    def test_merger(self):
        rows=[[m.c.T//2]*4 for _ in range(2)]+[[0]*4]
        self.assertEqual(m.compress(rows,14).tolist(),[[1.]*4])

    def test_disjoint(self):
        z=m.np.eye(4)
        weights=m.rows(z,z)
        for s in (.5,.6):
            trial=m.search(weights,s)
            a=(.75**(1-s)*.95**s+.25**(1-s)*.05**s)
            self.assertAlmostEqual(trial["affinity_units"]/1e12,a,places=10)
            for row in trial["choices"]:
                self.assertEqual(sum(row[:4]),m.W)
                self.assertEqual(sum(row[4:]),m.W)
