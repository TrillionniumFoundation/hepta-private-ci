from types import SimpleNamespace
from unittest import TestCase

import numpy as np

from ..model import initialize
from ..native_edit.native import Native
from ..native_edit.update import mixed_moment
from .update import drift,estimate,execute,rhs


class Calibration(TestCase):
    def test_drift(self):
        rng = np.random.default_rng(78)
        u = np.linalg.qr(rng.normal(size=(241,241)))[0]
        d = np.linspace(0.,3.,241)
        b = rng.normal(size=241)
        n = 37
        spectrum = (d,u)
        approx = estimate(spectrum,n,b)
        h = (u*(4+n*d))@u.T
        np.testing.assert_allclose(h@approx,b,atol=1e-10)
        for ratio in (0.,.1,1.,5.,1e3):
            gram = (u*(ratio*n*d))@u.T
            v,x,report = drift(spectrum,n,gram,b)
            np.testing.assert_array_equal(v,approx)
            self.assertLessEqual(report["relative"],report["tight"]+1e-9)
            if ratio==5.:
                self.assertIsNone(report["loose"])
            if ratio==1.:
                np.testing.assert_allclose(x,v,atol=1e-10)

    def test_rhs(self):
        rng = np.random.default_rng(413)
        z = rng.normal(size=(1507,241)).astype(np.float32)
        y = rng.normal(size=1507)
        np.testing.assert_array_equal(rhs(z,y),mixed_moment(z,y)[1])

    def test_isolation_and_rebuild(self):
        native = Native()
        rng = np.random.default_rng(972)
        data = SimpleNamespace(x=rng.normal(size=(2048,320)).astype(np.float32),
                               y=rng.integers(2,size=2048).astype(np.float32))
        groups = np.split(np.arange(1024),8)
        cal = np.arange(1024,2048)
        p = initialize(82,2,True,dtype=float)
        hi = np.ones((7,5))
        a,t,one = execute(native,data,cal,groups,p,hi)
        data.y[cal] = np.nan
        b,_,two = execute(native,data,cal,groups,p,hi)
        for k in a:
            np.testing.assert_array_equal(a[k],b[k])
        for u,v in zip(one,two,strict=True):
            np.testing.assert_array_equal(u,v)
        np.testing.assert_allclose(a["removed"],a["rebuilt"],atol=1e-10)
        self.assertEqual(t["cold"]["cpu"],t["charged"]["cpu"]+t["acquire"]["cpu"])
