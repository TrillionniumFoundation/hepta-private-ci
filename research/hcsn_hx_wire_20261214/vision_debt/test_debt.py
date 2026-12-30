"""Small independent checks of the paired protocol."""
import unittest
import gradient
import write
from common import np,pen,drive,BRANCHES,branch_context


class TestContract(unittest.TestCase):
    def test_contact_and_center(self):
        for branch in ("A/put","B/put"):
            d = drive(branch)
            np.testing.assert_allclose(d.reference(0.),[0.,1.,0.,0.],atol=1e-13)
            np.testing.assert_allclose(d.reference(-.075),[0.,1.,0.,0.],atol=1e-13)
            self.assertGreater(d.h.D,0.)
            self.assertAlmostEqual(d.h.Q,d.q*d.h.D,places=12)

    def test_reverse(self):
        for branch in BRANCHES:
            gradient.validate(gradient.gradient(branch))

    def test_context_restored(self):
        previous = pen.dynamics
        with branch_context("B/put") as kind:
            self.assertEqual(kind,"hx")
            self.assertIsNot(pen.dynamics,previous)
        self.assertIs(pen.dynamics,previous)

    def test_order_independence_in_rank_deficiency(self):
        rng = np.random.default_rng(341)
        a = rng.normal(size=(52,17))
        x = np.column_stack([a, a[:,0], np.ones(len(a))])
        z = np.column_stack([a[:,1],a[:,1],np.zeros(len(a)),rng.normal(size=(52,13))])
        y = rng.normal(size=(52,11))
        inserted,full,stats = write.replay(x,y,z)
        stats["score_max"] = float(np.max(abs(np.column_stack([z,x])@(inserted-full))))
        write.validate_row(dict(stats=stats))
        np.testing.assert_allclose(inserted,full,atol=1e-10)


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        unittest.main()
