import unittest
import numpy as np
from agent import screen
from joint import check
from mixtures import saddle


class Planner(unittest.TestCase):
    def setUp(self):
        self.good = dict(name='frozen', C_eligible=True, fits_original_budget=True, stress_mask=0,all_condition_mask=0,
                         F_nominal_and_coverage_mask=0, reverted=True)

    def test_no_reselection(self):
        self.assertEqual(screen([self.good], 'WAIT')[0], 'retain_original')
        failed = dict(self.good,name='candidate',stress_mask=4)
        self.assertEqual(screen([self.good,failed], 'candidate')[0], 'retain_original')
        self.assertEqual(screen([self.good], 'frozen')[0], 'offline_review_only')

    def test_veto(self):
        for key,val in [('C_eligible',False),('fits_original_budget',False),('stress_mask',1),('all_condition_mask',2),
                        ('F_nominal_and_coverage_mask',8),('F_nominal_and_coverage_mask',4)]:
            self.assertEqual(screen([{**self.good,key:val}], 'frozen')[0], 'retain_original')
        with self.assertRaises(RuntimeError):
            screen([dict(self.good,reverted=False)], 'frozen')
        with self.assertRaises(RuntimeError):
            screen([self.good,self.good], 'frozen')

    def test_unknown_verdict(self):
        for mask in [None,True,-1,4096,'0']:
            with self.assertRaises(RuntimeError):
                screen([dict(self.good,all_condition_mask=mask)],'frozen')
        broken=self.good.copy()
        del broken['all_condition_mask']
        with self.assertRaises(RuntimeError):
            screen([broken],'frozen')

    def test_exact_saddle(self):
        a = saddle(np.array([[2.,-1.],[-1.,2.]]))
        self.assertEqual(a['lower'],.5)
        self.assertEqual(a['upper'],.5)
        b = saddle(np.array([[-2.,-1.],[-1.,-2.]]))
        self.assertEqual(b['upper'],-1.5)

    def test_complete_intersections(self):
        self.assertEqual(check(),3420)


if __name__=='__main__':
    unittest.main()
