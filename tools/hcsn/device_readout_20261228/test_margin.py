import unittest
import numpy as np
from .margin import cases,OFFSETS,summarize,TOL


class Reachable(unittest.TestCase):
    def setUp(self):
        self.ids=np.repeat(np.arange(4),39)
        self.ys=np.tile(np.repeat([-1,0,1],13),4)
        self.cost=np.tile(.5+OFFSETS,12)
        self.rows=np.column_stack([self.ids,self.ys,self.cost,np.ones((156,4))]).astype('<f4')

    def test_domain(self):
        x=cases(self.ids,self.ys,self.cost)
        valid,seen,fee,permit=np.split(x[:,0,:16],4,axis=-1)
        np.testing.assert_array_equal(abs(valid),seen)
        np.testing.assert_array_equal(valid.sum(axis=1),self.ys)
        np.testing.assert_array_equal(permit.sum(axis=1),np.ones(156))
        np.testing.assert_array_equal(permit.argmax(axis=1),self.ids)
        np.testing.assert_array_equal(fee[np.arange(156),self.ids],self.cost)
        np.testing.assert_allclose((x*x).sum(axis=-1),16.,atol=2e-6)

    def test_either_endpoint(self):
        self.rows[:2,3]=0
        self.rows[:2,5]=1.e-6
        self.rows[2,4]=-1.e-6
        self.rows[2,6]=1.e-6
        r=summarize(self.rows)
        self.assertEqual(r['flips'],3)
        self.assertEqual(r['cpu_defer'],3)
        self.assertEqual(r['gpu_defer'],3)
        self.assertEqual(r['over'],0)
        self.assertEqual(r['cpu_unflagged'],0)

    def test_bad_layout_or_price(self):
        for col in range(3):
            bad=self.rows.copy()
            bad[3,col]=100.
            with self.assertRaises(ValueError):
                summarize(bad)
        with self.assertRaises(ValueError):
            summarize(self.rows[:-1])

    def test_exceedance_not_hidden(self):
        self.rows[0,5]=-1.
        r=summarize(self.rows)
        self.assertEqual(r['flips'],1)
        self.assertEqual(r['over'],1)
        self.assertEqual(r['cpu_unflagged'],1)
