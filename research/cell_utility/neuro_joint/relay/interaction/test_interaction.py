import json
from unittest import TestCase

import numpy as np

from ..corpus import Corpus
from ..model import forward,initialize
from ..graph import ring,BASE
from .contrasts import ORDERS, PAIRS, REACH, choose, paired_rows, swap
from .fit import HERE, signatures
from .probes import design, masks, projection


class Contrasts(TestCase):
    def test_cauchy_extremizer(self):
        # On a four-point uniform square, f(i,j)=i*j on {-1,1}^2.
        # Zero is an optimal additive approximation.
        f = np.array([1.,-1.,-1.,1.])
        x = np.array([[1,1,1],[1,1,-1],[1,-1,1],[1,-1,-1]],dtype=float)
        mixed = f[3]-f[1]-f[2]+f[0]
        linear = x @ np.linalg.lstsq(x,f,rcond=None)[0]
        self.assertAlmostEqual(mixed**2/16,float(np.mean((linear-f)**2)))

    def test_all_orders_and_support(self):
        self.assertEqual(len(ORDERS),2520)
        self.assertEqual(len(set(map(tuple,REACH))),2520)
        np.testing.assert_array_equal(REACH.sum(axis=0),1440)
        rng = np.random.default_rng(33)
        x,y = rng.normal(size=(2,11,320))
        p = initialize(5,1,dtype=np.float64)
        for j in (0,37,700,1510,2519):
            g = ring(ORDERS[j])
            def f(*cols):
                return forward(p,swap(x,y,*cols),g)[0]
            contrast = np.stack([f(i,k)-f(i)-f(k)+f() for i,k in PAIRS])
            self.assertLess(abs(contrast[~REACH[j]]).max(),1e-12)
            self.assertGreater(abs(contrast[REACH[j]]).max(),1e-5)

    def test_donors(self):
        x = np.zeros((15,320))
        x[-3:,0] = 1.
        ids = np.arange(15)//3
        mask = np.ones(5,dtype=bool)
        a,b,skip = paired_rows(ids,mask,x,1,True)
        self.assertEqual(skip,1)
        self.assertTrue((ids[a]!=ids[b]).all())
        self.assertEqual(set(ids[a]),set(ids[b]))
        self.assertTrue((x[a,0]==x[b,0]).all())

    def test_basis(self):
        rng = np.random.default_rng(44)
        x = rng.normal(size=(128,320))
        data = Corpus(x,rng.integers(0,2,len(x)),np.arange(128),np.ones(128),
                      np.array([]),{})
        basis = projection(data,data.ids)
        z = design(x,basis)
        self.assertEqual(z.shape,(128,769))
        np.testing.assert_array_equal(z[:,1:321],x)
        data.half[11] = 0
        with self.assertRaises(ValueError):
            projection(data,data.ids)

    def test_price(self):
        f = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(f["program"],signatures())
        self.assertEqual(f["chosen"],choose(f["conditions"]["aligned"]))
        groups,_ = masks(f["chosen"])
        self.assertEqual(f["probes"]["heads"]["selected"]["parameters"],577)
        for k,v in groups.items():
            self.assertEqual(f["probes"]["heads"][k]["pairs"],v.sum())
        for report in f["conditions"].values():
            self.assertAlmostEqual(report["bounds"]["uniform_missed"],12/28)
            self.assertLess(report["max_missing_contrast"],1e-10)
