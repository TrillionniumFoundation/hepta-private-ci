"""Proof obligations on synthetic geometry and the frozen self-written centers."""
import unittest

import numpy as np

if __package__:
    from . import pen_orbit_local as local
else:
    import pen_orbit_local as local

o, m = local.o, local.m


class Orbit(unittest.TestCase):
    def test_affine_and_orientation(self):
        x = np.random.default_rng(191).normal(size=(20,8,2))
        z = x @ np.array([[2.,.3],[-.7,.6]]) + [7.,-8.]
        a = o.area(x)
        np.testing.assert_allclose(o.area(z), a, atol=2e-14, rtol=0)
        np.testing.assert_allclose(o.area(z*[-1,1]), -a, atol=2e-14, rtol=0)
        line = np.c_[np.arange(8), np.zeros(8)][None]
        np.testing.assert_allclose(o.area(line),o.area(line @ [[.3,.8],[-1,1]]),atol=1e-14)
        self.assertGreater(np.linalg.norm(o.area(line)-o.area(line*0)),1.)

    def test_ordered_repetitions(self):
        p = np.array([[0.,0.],[1.,0.],[1.,1.]])
        x = p[[0,0,0,1,1,1,2,2]][None]
        y = p[[0,0,1,1,1,2,2,2]][None]
        self.assertEqual(float(o.frechet(x,y)[0,0]), 0.)
        self.assertGreater(float(o.frechet(x,y[:,::-1])[0,0]), 0.)
        np.testing.assert_allclose(o.arc(x),o.arc(y),atol=0)

    def test_arc_retiming_and_pen_lift_ambiguity(self):
        a = np.c_[np.linspace(0,1,8), np.zeros(8)][None]
        b = a**3
        np.testing.assert_allclose(o.arc(a),o.arc(b),atol=1e-15)
        self.assertGreater(float(o.frechet(a,b)[0,0]),0)
        # No contact bit is retained. Splitting at the same point is invisible.
        u = o.repair.resample([[[0,0],[1,1],[2,0]]])
        v = o.repair.resample([[[0,0],[1,1]],[[1,1],[2,0]]])
        self.assertEqual(u,v)

    def test_integer_margin_and_clash(self):
        d = np.array([1, 7, 9, 31, 1024], dtype=np.int64)
        allowed = np.array([400, 533, 2048, 12, 256])
        gain = 553
        for tau in (1, 21, 300):
            upper = (gain*tau)//(tau+d)
            slope, reject = o.coefficient(d, allowed, upper, True)
            self.assertFalse(reject)
            self.assertTrue(np.all(local.tap(d, gain, slope, tau)<=allowed))
        slope, reject = o.coefficient(d, allowed, gain, True)
        self.assertFalse(reject)
        self.assertTrue(np.all(o.bonus(d,gain,slope,True)<=allowed))
        self.assertTrue(o.coefficient(np.array([0]), np.array([0]), gain, True)[1])

    def test_taper_and_flat(self):
        d = np.array([0,3,7,11,97,10**5])
        np.testing.assert_array_equal(o.bonus(d, 80, 0, True), [80]*len(d))
        taper = local.tap(d, 80, 0, 7)
        self.assertEqual((taper[0],taper[2],taper[-1]),(80,40,0))
        self.assertTrue(np.all(np.diff(taper)<=0))

    def test_exact_budget_legacy_and_routing(self):
        old, fields = local.trial.law()
        self.assertEqual({len(v) for v in fields.values()},{800})
        initial = [m.Row(c,p,s,b) for c,_,p,b,s in o.unpack(fields["h_all_nearest"])]
        self.assertEqual(m.encode(initial), m.encode(old))
        p = np.eye(3,dtype="i8")*30
        s = p.copy()
        o.apply(s,p,o.route_ids(p),np.zeros(3,dtype="i8"),(2,0,bytes(16),300,0),True)
        np.testing.assert_array_equal(m.decide(s),[2,1,2])


if __name__=="__main__":
    unittest.main()
