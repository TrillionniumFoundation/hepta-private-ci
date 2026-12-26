import json
from itertools import product
import unittest

import numpy as np

from .study_pair import (Q, count, closed, diagnostics, frame, HERE, models, normal,
                         split_sum)
from .pairs import fixtures, reference


class Coupled(unittest.TestCase):
    def test_small_rational(self):
        for u in product(range(4),repeat=4):
            v = np.array(u).reshape(2,1,2)
            w = reference(v,4)
            self.assertEqual(closed(v),w.astype("<i4").tobytes())
            h,r = normal(v)
            self.assertTrue(np.allclose(w[:,0],np.linalg.solve(h[0],r[0])*Q,rtol=0,atol=.500001))

    def test_grid_difference(self):
        found = 0
        for u in product(range(3),repeat=4):
            v = np.array(u).reshape(2,1,2)
            w = reference(v,4)
            a = diagnostics(v,w)
            h,r = normal(v)
            def objective(z):
                return int((z*(h[0].astype(np.int64)@z-2*Q*r[0].astype(np.int64))).sum())
            # Sum the independent per-action improvements.
            diff = 0
            for k in (0,1):
                values = []
                for delta in product(range(-2,3),repeat=2):
                    q = w[:,0].copy()
                    q[:,k] += delta
                    values.append(objective(q))
                diff += objective(w[:,0])-min(values)
            self.assertEqual(a['loss_gap_units'],diff)
            found += bool(diff)
        self.assertGreater(found,0)

    def test_count_withdraw(self):
        rng = np.random.default_rng(0)
        x = rng.integers(0,2,size=(111,65))
        y = np.eye(2,dtype=int)[x[:,1]]
        c = count(x,y)
        np.testing.assert_array_equal(c-count(x[:12],y[:12]),count(x[12:],y[12:]))
        w = reference(c,4)
        heads = models(c,w,None)["independent"]
        self.assertEqual(heads.shape,(16,2,65))
        self.assertLessEqual(np.abs(heads).max(),4*Q)
        np.testing.assert_array_equal(heads.sum(axis=0)[:,:64],w[1].T)
        with self.assertRaises(ValueError):
            frame(-c,4)
        with self.assertRaises(ValueError):
            frame(c,65536)

    def test_stored(self):
        v = json.loads((HERE/"pair_results.json").read_bytes())
        info = v["native"]
        self.assertEqual(info["coefficients"],43152)
        self.assertEqual(info["cases"],92)
        self.assertEqual(len(v["deleted"]),4)
        self.assertEqual(v["grid"]["pooled"]["improvable"],35)
        for p in v["panels"].values():
            for arm in p.values():
                for name,m in arm.items():
                    self.assertEqual(m["n"],sum(m["counts"]))
                    self.assertEqual(m["hit"],sum(m["per_class"]))
                    self.assertEqual(len(m["heads"]),2 if name=="independent" else 1)
            self.assertEqual(p["pooled"]["independent"]["per_class"][0],0)
